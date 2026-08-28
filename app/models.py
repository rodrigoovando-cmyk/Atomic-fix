from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


class Habit(Base):
    __tablename__ = "habits"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    category = Column(String, nullable=False, default="fisico")  # fisico | psicologico | social
    frequency = Column(String, nullable=False, default="diario")  # diario | semanal
    target_days_per_week = Column(Integer, nullable=True)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    checkins = relationship(
        "HabitCheckin", back_populates="habit", cascade="all, delete-orphan"
    )


class HabitCheckin(Base):
    __tablename__ = "habit_checkins"

    id = Column(Integer, primary_key=True)
    habit_id = Column(Integer, ForeignKey("habits.id"), nullable=False)
    date = Column(Date, nullable=False)
    completed = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    habit = relationship("Habit", back_populates="checkins")

    __table_args__ = (UniqueConstraint("habit_id", "date", name="uq_habit_date"),)


class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False, default="efectivo")  # efectivo|banco|tarjeta
    initial_balance = Column(Numeric(12, 2), default=0)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    transactions = relationship(
        "Transaction", back_populates="account", foreign_keys="Transaction.account_id"
    )


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)
    kind = Column(String, nullable=False)  # ingreso | gasto


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    type = Column(String, nullable=False)  # ingreso | gasto | transferencia
    amount = Column(Numeric(12, 2), nullable=False)
    date = Column(Date, nullable=False)
    note = Column(String, nullable=True)

    transfer_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    recurring_transaction_id = Column(
        Integer, ForeignKey("recurring_transactions.id"), nullable=True
    )
    goal_id = Column(Integer, ForeignKey("goals.id"), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    account = relationship(
        "Account", foreign_keys=[account_id], back_populates="transactions"
    )
    transfer_account = relationship("Account", foreign_keys=[transfer_account_id])
    category = relationship("Category")
    goal = relationship("Goal", back_populates="linked_transactions")


class RecurringTransaction(Base):
    __tablename__ = "recurring_transactions"

    id = Column(Integer, primary_key=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    type = Column(String, nullable=False)  # ingreso | gasto
    amount = Column(Numeric(12, 2), nullable=False)
    day_of_month = Column(Integer, nullable=False)
    note = Column(String, nullable=True)
    active = Column(Boolean, default=True)
    last_applied_month = Column(String, nullable=True)  # "YYYY-MM"

    account = relationship("Account")
    category = relationship("Category")


class Budget(Base):
    __tablename__ = "budgets"

    id = Column(Integer, primary_key=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    month = Column(String, nullable=False)  # "YYYY-MM"
    limit_amount = Column(Numeric(12, 2), nullable=False)

    category = relationship("Category")

    __table_args__ = (
        UniqueConstraint("category_id", "month", name="uq_category_month"),
    )


class Goal(Base):
    __tablename__ = "goals"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)  # numerica | checklist
    target_value = Column(Numeric(12, 2), nullable=True)
    current_value = Column(Numeric(12, 2), default=0)
    deadline = Column(Date, nullable=True)
    priority = Column(String, nullable=False, default="media")  # alta|media|baja
    status = Column(String, nullable=False, default="activa")  # activa|completada|archivada
    created_at = Column(DateTime, default=datetime.utcnow)

    subtasks = relationship(
        "GoalSubtask", back_populates="goal", cascade="all, delete-orphan"
    )
    linked_transactions = relationship("Transaction", back_populates="goal")


class GoalSubtask(Base):
    __tablename__ = "goal_subtasks"

    id = Column(Integer, primary_key=True)
    goal_id = Column(Integer, ForeignKey("goals.id"), nullable=False)
    description = Column(String, nullable=False)
    done = Column(Boolean, default=False)
    order = Column(Integer, default=0)

    goal = relationship("Goal", back_populates="subtasks")
