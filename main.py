from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.database import Base, SessionLocal, engine
from app.models import Account, Category
from app.routers import dashboard, finances, goals, habits

Base.metadata.create_all(bind=engine)


def seed_defaults():
    db = SessionLocal()
    try:
        if db.query(Category).count() == 0:
            defaults = [
                ("Comida", "gasto"),
                ("Transporte", "gasto"),
                ("Renta", "gasto"),
                ("Entretenimiento", "gasto"),
                ("Salud", "gasto"),
                ("Ahorro", "gasto"),
                ("Sueldo", "ingreso"),
                ("Otros ingresos", "ingreso"),
            ]
            for name, kind in defaults:
                db.add(Category(name=name, kind=kind))
        if db.query(Account).count() == 0:
            db.add(Account(name="Efectivo", type="efectivo", initial_balance=0))
        db.commit()
    finally:
        db.close()


seed_defaults()

app = FastAPI(title="Atomic Fix")
app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(dashboard.router)
app.include_router(habits.router)
app.include_router(finances.router)
app.include_router(goals.router)
