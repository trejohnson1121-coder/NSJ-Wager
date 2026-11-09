"""
Simulated deposits and withdrawals. No real money moves: each one is just a ledger row.
In a licensed app, these are the places a payment provider would be called.
"""
from fastapi import APIRouter, Depends, HTTPException

import database as db
from auth import current_user_id, must_be
from models import MoneyRequest, User
from routers.users import load_user

router = APIRouter(prefix="/users", tags=["wallet"])


@router.post("/{user_id}/deposit", response_model=User)
def deposit(user_id: int, data: MoneyRequest, me: int = Depends(current_user_id)):
    must_be(user_id, me)
    with db.writing() as conn:
        load_user(conn, user_id)  # 404 if missing
        db.record(conn, user_id, "deposit", db.to_cents(data.amount), note="Simulated deposit")
        return load_user(conn, user_id)


@router.post("/{user_id}/withdraw", response_model=User)
def withdraw(user_id: int, data: MoneyRequest, me: int = Depends(current_user_id)):
    must_be(user_id, me)
    amount = db.to_cents(data.amount)
    with db.writing() as conn:
        load_user(conn, user_id)
        if db.balance_cents(conn, user_id) < amount:
            raise HTTPException(400, "Not enough balance")
        db.record(conn, user_id, "withdrawal", -amount, note="Simulated withdrawal")
        return load_user(conn, user_id)
