from datetime import datetime
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Goal, GoalSubtask
from app.services.goals import checklist_progress, deadline_urgency

router = APIRouter(prefix="/metas", tags=["metas"])
templates = Jinja2Templates(directory="app/templates")


def _parse_date(value: str):
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d").date()


@router.get("")
def list_goals(request: Request, db: Session = Depends(get_db)):
    goals = db.query(Goal).order_by(Goal.created_at.desc()).all()
    rows = []
    for g in goals:
        done, total = checklist_progress(g)
        rows.append(
            {
                "goal": g,
                "urgency": deadline_urgency(g.deadline),
                "checklist_done": done,
                "checklist_total": total,
            }
        )
    return templates.TemplateResponse(
        request, "goals/list.html", {"rows": rows}
    )


@router.get("/nueva")
def new_goal_form(request: Request):
    return templates.TemplateResponse(
        request, "goals/form.html", {"goal": None}
    )


@router.post("")
def create_goal(
    name: str = Form(...),
    type: str = Form(...),
    target_value: str = Form(None),
    deadline: str = Form(""),
    priority: str = Form("media"),
    db: Session = Depends(get_db),
):
    target = None
    if type == "numerica" and target_value:
        try:
            target = Decimal(target_value)
        except InvalidOperation:
            target = None

    goal = Goal(
        name=name,
        type=type,
        target_value=target,
        deadline=_parse_date(deadline),
        priority=priority,
    )
    db.add(goal)
    db.commit()
    return RedirectResponse(url=f"/metas/{goal.id}", status_code=303)


@router.get("/{goal_id}")
def goal_detail(goal_id: int, request: Request, db: Session = Depends(get_db)):
    goal = db.get(Goal, goal_id)
    done, total = checklist_progress(goal)
    return templates.TemplateResponse(
        request,
        "goals/detail.html",
        {
            "goal": goal,
            "urgency": deadline_urgency(goal.deadline),
            "checklist_done": done,
            "checklist_total": total,
        },
    )


@router.get("/{goal_id}/editar")
def edit_goal_form(goal_id: int, request: Request, db: Session = Depends(get_db)):
    goal = db.get(Goal, goal_id)
    return templates.TemplateResponse(
        request, "goals/form.html", {"goal": goal}
    )


@router.post("/{goal_id}")
def update_goal(
    goal_id: int,
    name: str = Form(...),
    target_value: str = Form(None),
    deadline: str = Form(""),
    priority: str = Form("media"),
    db: Session = Depends(get_db),
):
    goal = db.get(Goal, goal_id)
    goal.name = name
    if goal.type == "numerica" and target_value:
        try:
            goal.target_value = Decimal(target_value)
        except InvalidOperation:
            pass
    goal.deadline = _parse_date(deadline)
    goal.priority = priority
    db.commit()
    return RedirectResponse(url=f"/metas/{goal_id}", status_code=303)


@router.post("/{goal_id}/eliminar")
def delete_goal(goal_id: int, db: Session = Depends(get_db)):
    goal = db.get(Goal, goal_id)
    if goal:
        db.delete(goal)
        db.commit()
    return RedirectResponse(url="/metas", status_code=303)


@router.post("/{goal_id}/subtareas")
def add_subtask(goal_id: int, description: str = Form(...), db: Session = Depends(get_db)):
    order = db.query(GoalSubtask).filter_by(goal_id=goal_id).count()
    db.add(GoalSubtask(goal_id=goal_id, description=description, order=order))
    db.commit()
    return RedirectResponse(url=f"/metas/{goal_id}", status_code=303)


@router.post("/{goal_id}/subtareas/{subtask_id}/toggle")
def toggle_subtask(goal_id: int, subtask_id: int, db: Session = Depends(get_db)):
    subtask = db.get(GoalSubtask, subtask_id)
    subtask.done = not subtask.done
    db.commit()
    goal = db.get(Goal, goal_id)
    done, total = checklist_progress(goal)
    return {"done": subtask.done, "checklist_done": done, "checklist_total": total}


@router.post("/{goal_id}/subtareas/{subtask_id}/eliminar")
def delete_subtask(goal_id: int, subtask_id: int, db: Session = Depends(get_db)):
    subtask = db.get(GoalSubtask, subtask_id)
    if subtask:
        db.delete(subtask)
        db.commit()
    return RedirectResponse(url=f"/metas/{goal_id}", status_code=303)
