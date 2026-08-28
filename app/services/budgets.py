import calendar
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Budget, Transaction


def month_bounds(month: str):
    year, mon = map(int, month.split("-"))
    start = f"{year:04d}-{mon:02d}-01"
    last_day = calendar.monthrange(year, mon)[1]
    end = f"{year:04d}-{mon:02d}-{last_day:02d}"
    return start, end


def spent_by_category(db: Session, category_id: int, month: str) -> Decimal:
    start, end = month_bounds(month)
    total = (
        db.query(func.sum(Transaction.amount))
        .filter(
            Transaction.category_id == category_id,
            Transaction.type == "gasto",
            Transaction.date >= start,
            Transaction.date <= end,
        )
        .scalar()
    )
    return total or Decimal("0")


def budgets_with_progress(db: Session, month: str):
    budgets = db.query(Budget).filter_by(month=month).all()
    rows = []
    for b in budgets:
        spent = spent_by_category(db, b.category_id, month)
        limit = b.limit_amount or Decimal("0")
        pct = float(min((spent / limit) * 100, 100)) if limit else 0
        rows.append(
            {
                "budget": b,
                "spent": spent,
                "pct": round(pct, 1),
                "over_budget": spent > limit,
            }
        )
    return rows
