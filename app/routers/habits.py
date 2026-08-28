from datetime import date

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Habit, HabitCheckin
from app.services.streaks import completion_percentage, current_streak

router = APIRouter(prefix="/habitos", tags=["habitos"])
templates = Jinja2Templates(directory="app/templates")


@router.get("")
def list_habits(request: Request, db: Session = Depends(get_db)):
    habits = db.query(Habit).filter_by(active=True).order_by(Habit.created_at).all()
    today = date.today()
    rows = []
    for h in habits:
        checked_today = (
            db.query(HabitCheckin)
            .filter_by(habit_id=h.id, date=today, completed=True)
            .first()
            is not None
        )
        rows.append(
            {
                "habit": h,
                "checked_today": checked_today,
                "streak": current_streak(db, h),
            }
        )
    return templates.TemplateResponse(
        request, "habits/list.html", {"rows": rows}
    )


@router.get("/nuevo")
def new_habit_form(request: Request):
    return templates.TemplateResponse(
        request, "habits/form.html", {"habit": None}
    )


@router.post("")
def create_habit(
    name: str = Form(...),
    category: str = Form(""),
    frequency: str = Form("diario"),
    target_days_per_week: int = Form(None),
    db: Session = Depends(get_db),
):
    habit = Habit(
        name=name,
        category=category or None,
        frequency=frequency,
        target_days_per_week=target_days_per_week if frequency == "semanal" else None,
    )
    db.add(habit)
    db.commit()
    return RedirectResponse(url="/habitos", status_code=303)


@router.get("/{habit_id}/editar")
def edit_habit_form(habit_id: int, request: Request, db: Session = Depends(get_db)):
    habit = db.get(Habit, habit_id)
    return templates.TemplateResponse(
        request, "habits/form.html", {"habit": habit}
    )


@router.post("/{habit_id}")
def update_habit(
    habit_id: int,
    name: str = Form(...),
    category: str = Form(""),
    frequency: str = Form("diario"),
    target_days_per_week: int = Form(None),
    db: Session = Depends(get_db),
):
    habit = db.get(Habit, habit_id)
    habit.name = name
    habit.category = category or None
    habit.frequency = frequency
    habit.target_days_per_week = (
        target_days_per_week if frequency == "semanal" else None
    )
    db.commit()
    return RedirectResponse(url="/habitos", status_code=303)


@router.post("/{habit_id}/eliminar")
def delete_habit(habit_id: int, db: Session = Depends(get_db)):
    habit = db.get(Habit, habit_id)
    if habit:
        db.delete(habit)
        db.commit()
    return RedirectResponse(url="/habitos", status_code=303)


@router.get("/{habit_id}")
def habit_detail(habit_id: int, request: Request, db: Session = Depends(get_db)):
    habit = db.get(Habit, habit_id)
    return templates.TemplateResponse(
        request,
        "habits/detail.html",
        {
            "habit": habit,
            "streak": current_streak(db, habit),
            "pct": completion_percentage(db, habit),
        },
    )


@router.post("/{habit_id}/checkin")
def toggle_checkin(habit_id: int, db: Session = Depends(get_db)):
    habit = db.get(Habit, habit_id)
    today = date.today()
    checkin = (
        db.query(HabitCheckin).filter_by(habit_id=habit_id, date=today).first()
    )
    if checkin and checkin.completed:
        checkin.completed = False
    elif checkin:
        checkin.completed = True
    else:
        checkin = HabitCheckin(habit_id=habit_id, date=today, completed=True)
        db.add(checkin)
    db.commit()
    return {"completed": checkin.completed, "streak": current_streak(db, habit)}


@router.get("/{habit_id}/checkins")
def month_checkins(habit_id: int, month: str, db: Session = Depends(get_db)):
    year, mon = map(int, month.split("-"))
    checkins = (
        db.query(HabitCheckin)
        .filter_by(habit_id=habit_id, completed=True)
        .all()
    )
    days = [
        c.date.isoformat()
        for c in checkins
        if c.date.year == year and c.date.month == mon
    ]
    return {"days": days}
