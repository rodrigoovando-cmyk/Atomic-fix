from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Account, Transaction


def account_balance(db: Session, account: Account) -> Decimal:
    ins = (
        db.query(func.sum(Transaction.amount))
        .filter(Transaction.account_id == account.id, Transaction.type == "ingreso")
        .scalar()
        or Decimal("0")
    )
    outs = (
        db.query(func.sum(Transaction.amount))
        .filter(Transaction.account_id == account.id, Transaction.type == "gasto")
        .scalar()
        or Decimal("0")
    )
    transfers_out = (
        db.query(func.sum(Transaction.amount))
        .filter(
            Transaction.account_id == account.id,
            Transaction.type == "transferencia",
        )
        .scalar()
        or Decimal("0")
    )
    transfers_in = (
        db.query(func.sum(Transaction.amount))
        .filter(
            Transaction.transfer_account_id == account.id,
            Transaction.type == "transferencia",
        )
        .scalar()
        or Decimal("0")
    )
    return account.initial_balance + ins - outs - transfers_out + transfers_in


def total_balance(db: Session) -> Decimal:
    accounts = db.query(Account).filter_by(active=True).all()
    return sum((account_balance(db, a) for a in accounts), Decimal("0"))
