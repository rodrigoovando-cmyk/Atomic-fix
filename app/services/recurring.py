from datetime import date

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import RecurringTransaction, Transaction


def current_month() -> str:
    today = date.today()
    return f"{today.year:04d}-{today.month:02d}"


def apply_due_recurring(db: Session) -> int:
    month = current_month()
    due = (
        db.query(RecurringTransaction)
        .filter(
            RecurringTransaction.active.is_(True),
            or_(
                RecurringTransaction.last_applied_month.is_(None),
                RecurringTransaction.last_applied_month != month,
            ),
        )
        .all()
    )

    applied = 0
    today = date.today()
    for r in due:
        txn = Transaction(
            account_id=r.account_id,
            category_id=r.category_id,
            type=r.type,
            amount=r.amount,
            date=today,
            note=r.note,
            recurring_transaction_id=r.id,
        )
        db.add(txn)
        r.last_applied_month = month
        applied += 1

    if applied:
        db.commit()
    return applied
