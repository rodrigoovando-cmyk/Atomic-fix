import calendar
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Account,
    Budget,
    Category,
    Goal,
    RecurringTransaction,
    Transaction,
)
from app.services.budgets import budgets_with_progress
from app.services.finances import account_balance, total_balance
from app.services.goals import recalc_goal_progress
from app.services.recurring import apply_due_recurring, current_month

router = APIRouter(prefix="/finanzas", tags=["finanzas"])
templates = Jinja2Templates(directory="app/templates")


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


@router.get("")
def dashboard(request: Request, month: str = None, db: Session = Depends(get_db)):
    applied = apply_due_recurring(db)
    month = month or current_month()
    year, mon = map(int, month.split("-"))
    start = date(year, mon, 1)
    end = date(year, mon, calendar.monthrange(year, mon)[1])

    ingresos = (
        db.query(func.sum(Transaction.amount))
        .filter(
            Transaction.type == "ingreso",
            Transaction.date >= start,
            Transaction.date <= end,
        )
        .scalar()
        or Decimal("0")
    )
    gastos = (
        db.query(func.sum(Transaction.amount))
        .filter(
            Transaction.type == "gasto",
            Transaction.date >= start,
            Transaction.date <= end,
        )
        .scalar()
        or Decimal("0")
    )

    return templates.TemplateResponse(
        request,
        "finances/dashboard.html",
        {
            "balance_total": total_balance(db),
            "month": month,
            "ingresos": ingresos,
            "gastos": gastos,
            "applied_recurring": applied,
        },
    )


@router.get("/api/resumen")
def resumen_api(month: str = None, db: Session = Depends(get_db)):
    month = month or current_month()
    year, mon = map(int, month.split("-"))
    start = date(year, mon, 1)
    end = date(year, mon, calendar.monthrange(year, mon)[1])

    por_categoria = (
        db.query(Category.name, func.sum(Transaction.amount))
        .join(Transaction, Transaction.category_id == Category.id)
        .filter(
            Transaction.type == "gasto",
            Transaction.date >= start,
            Transaction.date <= end,
        )
        .group_by(Category.name)
        .all()
    )

    meses = []
    ingresos_por_mes = []
    gastos_por_mes = []
    cursor_year, cursor_mon = year, mon
    for _ in range(6):
        m_start = date(cursor_year, cursor_mon, 1)
        m_end = date(cursor_year, cursor_mon, calendar.monthrange(cursor_year, cursor_mon)[1])
        ing = (
            db.query(func.sum(Transaction.amount))
            .filter(Transaction.type == "ingreso", Transaction.date >= m_start, Transaction.date <= m_end)
            .scalar()
            or Decimal("0")
        )
        gas = (
            db.query(func.sum(Transaction.amount))
            .filter(Transaction.type == "gasto", Transaction.date >= m_start, Transaction.date <= m_end)
            .scalar()
            or Decimal("0")
        )
        meses.insert(0, f"{cursor_year:04d}-{cursor_mon:02d}")
        ingresos_por_mes.insert(0, float(ing))
        gastos_por_mes.insert(0, float(gas))
        cursor_mon -= 1
        if cursor_mon == 0:
            cursor_mon = 12
            cursor_year -= 1

    return {
        "categorias": [c[0] for c in por_categoria],
        "montos_categoria": [float(c[1]) for c in por_categoria],
        "meses": meses,
        "ingresos_por_mes": ingresos_por_mes,
        "gastos_por_mes": gastos_por_mes,
    }


# --- Transacciones ---


@router.get("/transacciones")
def list_transactions(request: Request, db: Session = Depends(get_db)):
    transactions = (
        db.query(Transaction).order_by(Transaction.date.desc(), Transaction.id.desc()).all()
    )
    accounts = db.query(Account).filter_by(active=True).all()
    categories = db.query(Category).all()
    goals = db.query(Goal).filter_by(type="numerica", status="activa").all()
    return templates.TemplateResponse(
        request,
        "finances/transactions.html",
        {
            "transactions": transactions,
            "accounts": accounts,
            "categories": categories,
            "goals": goals,
            "today": date.today().isoformat(),
        },
    )


@router.post("/transacciones")
def create_transaction(
    account_id: int = Form(...),
    type: str = Form(...),
    amount: str = Form(...),
    category_id: int = Form(None),
    transfer_account_id: int = Form(None),
    goal_id: int = Form(None),
    date_str: str = Form(...),
    note: str = Form(""),
    db: Session = Depends(get_db),
):
    try:
        amount_dec = Decimal(amount)
    except InvalidOperation:
        amount_dec = Decimal("0")

    txn = Transaction(
        account_id=account_id,
        category_id=category_id if category_id else None,
        type=type,
        amount=amount_dec,
        date=_parse_date(date_str),
        note=note or None,
        transfer_account_id=transfer_account_id if type == "transferencia" else None,
        goal_id=goal_id if goal_id else None,
    )
    db.add(txn)
    db.commit()

    if txn.goal_id:
        recalc_goal_progress(db, txn.goal_id)

    return RedirectResponse(url="/finanzas/transacciones", status_code=303)


@router.post("/transacciones/{txn_id}/eliminar")
def delete_transaction(txn_id: int, db: Session = Depends(get_db)):
    txn = db.get(Transaction, txn_id)
    goal_id = txn.goal_id if txn else None
    if txn:
        db.delete(txn)
        db.commit()
    if goal_id:
        recalc_goal_progress(db, goal_id)
    return RedirectResponse(url="/finanzas/transacciones", status_code=303)


# --- Cuentas ---


@router.get("/cuentas")
def list_accounts(request: Request, db: Session = Depends(get_db)):
    accounts = db.query(Account).filter_by(active=True).all()
    rows = [{"account": a, "balance": account_balance(db, a)} for a in accounts]
    return templates.TemplateResponse(
        request, "finances/accounts.html", {"rows": rows}
    )


@router.post("/cuentas")
def create_account(
    name: str = Form(...),
    type: str = Form("efectivo"),
    initial_balance: str = Form("0"),
    db: Session = Depends(get_db),
):
    try:
        balance = Decimal(initial_balance)
    except InvalidOperation:
        balance = Decimal("0")
    account = Account(name=name, type=type, initial_balance=balance)
    db.add(account)
    db.commit()
    return RedirectResponse(url="/finanzas/cuentas", status_code=303)


@router.post("/cuentas/{account_id}/eliminar")
def delete_account(account_id: int, db: Session = Depends(get_db)):
    account = db.get(Account, account_id)
    if account:
        account.active = False
        db.commit()
    return RedirectResponse(url="/finanzas/cuentas", status_code=303)


# --- Presupuestos ---


@router.get("/presupuestos")
def list_budgets(request: Request, month: str = None, db: Session = Depends(get_db)):
    month = month or current_month()
    categories = db.query(Category).filter_by(kind="gasto").all()
    rows = budgets_with_progress(db, month)
    budgeted_category_ids = {r["budget"].category_id for r in rows}
    return templates.TemplateResponse(
        request,
        "finances/budgets.html",
        {
            "month": month,
            "rows": rows,
            "categories": categories,
            "budgeted_category_ids": budgeted_category_ids,
        },
    )


@router.post("/presupuestos")
def upsert_budget(
    category_id: int = Form(...),
    month: str = Form(...),
    limit_amount: str = Form(...),
    db: Session = Depends(get_db),
):
    try:
        limit_dec = Decimal(limit_amount)
    except InvalidOperation:
        limit_dec = Decimal("0")

    budget = (
        db.query(Budget).filter_by(category_id=category_id, month=month).first()
    )
    if budget:
        budget.limit_amount = limit_dec
    else:
        db.add(Budget(category_id=category_id, month=month, limit_amount=limit_dec))
    db.commit()
    return RedirectResponse(url=f"/finanzas/presupuestos?month={month}", status_code=303)


# --- Recurrentes ---


@router.get("/recurrentes")
def list_recurring(request: Request, db: Session = Depends(get_db)):
    recurring = db.query(RecurringTransaction).filter_by(active=True).all()
    accounts = db.query(Account).filter_by(active=True).all()
    categories = db.query(Category).all()
    month = current_month()
    return templates.TemplateResponse(
        request,
        "finances/recurring.html",
        {
            "recurring": recurring,
            "accounts": accounts,
            "categories": categories,
            "current_month": month,
        },
    )


@router.post("/recurrentes")
def create_recurring(
    account_id: int = Form(...),
    type: str = Form(...),
    amount: str = Form(...),
    category_id: int = Form(None),
    day_of_month: int = Form(...),
    note: str = Form(""),
    db: Session = Depends(get_db),
):
    try:
        amount_dec = Decimal(amount)
    except InvalidOperation:
        amount_dec = Decimal("0")

    recurring = RecurringTransaction(
        account_id=account_id,
        category_id=category_id if category_id else None,
        type=type,
        amount=amount_dec,
        day_of_month=min(max(day_of_month, 1), 28),
        note=note or None,
    )
    db.add(recurring)
    db.commit()
    return RedirectResponse(url="/finanzas/recurrentes", status_code=303)


@router.post("/recurrentes/{recurring_id}/eliminar")
def delete_recurring(recurring_id: int, db: Session = Depends(get_db)):
    recurring = db.get(RecurringTransaction, recurring_id)
    if recurring:
        recurring.active = False
        db.commit()
    return RedirectResponse(url="/finanzas/recurrentes", status_code=303)


@router.post("/recurrentes/aplicar")
def apply_recurring(db: Session = Depends(get_db)):
    apply_due_recurring(db)
    return RedirectResponse(url="/finanzas/recurrentes", status_code=303)
