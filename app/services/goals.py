from datetime import date
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Goal, Transaction


def recalc_goal_progress(db: Session, goal_id: int) -> None:
    goal = db.get(Goal, goal_id)
    if goal is None or goal.type != "numerica":
        return

    total = (
        db.query(func.sum(Transaction.amount))
        .filter(Transaction.goal_id == goal_id)
        .scalar()
    )
    goal.current_value = total or Decimal("0")

    if goal.target_value and goal.current_value >= goal.target_value:
        goal.status = "completada"
    elif goal.status == "completada":
        goal.status = "activa"

    db.commit()


def deadline_urgency(deadline: date | None) -> str | None:
    if deadline is None:
        return None
    days_left = (deadline - date.today()).days
    if days_left < 0:
        return "vencida"
    if days_left <= 7:
        return "urgente"
    if days_left <= 30:
        return "proxima"
    return "normal"


def checklist_progress(goal: Goal) -> tuple[int, int]:
    total = len(goal.subtasks)
    done = sum(1 for s in goal.subtasks if s.done)
    return done, total
