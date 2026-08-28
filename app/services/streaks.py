from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.models import Habit, HabitCheckin


def current_streak(db: Session, habit: Habit) -> int:
    if habit.frequency == "semanal":
        return _current_streak_weekly(db, habit)
    return _current_streak_daily(db, habit.id)


def _current_streak_daily(db: Session, habit_id: int) -> int:
    dates = {
        c.date
        for c in db.query(HabitCheckin)
        .filter_by(habit_id=habit_id, completed=True)
        .all()
    }
    streak = 0
    cursor = date.today()
    if cursor not in dates:
        cursor -= timedelta(days=1)
    while cursor in dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def _current_streak_weekly(db: Session, habit: Habit) -> int:
    target = habit.target_days_per_week or 1
    checkins = (
        db.query(HabitCheckin)
        .filter_by(habit_id=habit.id, completed=True)
        .all()
    )
    weeks: dict[tuple[int, int], int] = {}
    for c in checkins:
        iso_year, iso_week, _ = c.date.isocalendar()
        key = (iso_year, iso_week)
        weeks[key] = weeks.get(key, 0) + 1

    streak = 0
    cursor = date.today()
    cursor_key = cursor.isocalendar()[:2]
    if weeks.get(cursor_key, 0) < target:
        cursor -= timedelta(weeks=1)
        cursor_key = cursor.isocalendar()[:2]

    while weeks.get(cursor_key, 0) >= target:
        streak += 1
        cursor -= timedelta(weeks=1)
        cursor_key = cursor.isocalendar()[:2]

    return streak


def completion_percentage(db: Session, habit: Habit) -> float:
    completed = (
        db.query(HabitCheckin).filter_by(habit_id=habit.id, completed=True).count()
    )
    days_since_creation = max((date.today() - habit.created_at.date()).days + 1, 1)

    if habit.frequency == "semanal":
        target = habit.target_days_per_week or 1
        weeks_elapsed = max(days_since_creation / 7, 1)
        expected = weeks_elapsed * target
    else:
        expected = days_since_creation

    pct = (completed / expected) * 100
    return round(min(pct, 100), 1)
