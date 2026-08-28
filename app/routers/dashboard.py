from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Goal, Habit, HabitCheckin
from app.services.finances import total_balance
from app.services.goals import deadline_urgency
from app.services.streaks import current_streak

router = APIRouter(tags=["dashboard"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/")
def home(request: Request, db: Session = Depends(get_db)):
    today = date.today()

    habits = db.query(Habit).filter_by(active=True).all()
    habit_rows = []
    for h in habits:
        checked_today = (
            db.query(HabitCheckin)
            .filter_by(habit_id=h.id, date=today, completed=True)
            .first()
            is not None
        )
        habit_rows.append(
            {"habit": h, "checked_today": checked_today, "streak": current_streak(db, h)}
        )

    goals = (
        db.query(Goal)
        .filter(Goal.status == "activa", Goal.deadline.isnot(None))
        .order_by(Goal.deadline)
        .limit(5)
        .all()
    )
    goal_rows = [{"goal": g, "urgency": deadline_urgency(g.deadline)} for g in goals]

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "habit_rows": habit_rows,
            "goal_rows": goal_rows,
            "balance_total": total_balance(db),
        },
    )
