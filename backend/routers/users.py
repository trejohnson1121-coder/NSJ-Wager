import sqlite3

from fastapi import APIRouter, HTTPException

import database as db
from models import Transaction, User, UserCreate

router = APIRouter(prefix="/users", tags=["users"])


def load_user(conn, user_id: int) -> User:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise HTTPException(404, "User not found")
    return User(
        id=row["id"], username=row["username"], display_name=row["display_name"],
        balance=db.to_dollars(db.balance_cents(conn, user_id)),  # always from the ledger
    )


def to_transaction(row) -> Transaction:
    return Transaction(
        id=row["id"], user_id=row["user_id"], type=row["type"],
        amount=db.to_dollars(row["amount_cents"]), bet_id=row["bet_id"],
        group_bet_id=row["group_bet_id"], note=row["note"], created_at=row["created_at"],
    )


@router.get("", response_model=list[User])
def list_users():
    with db.reading() as conn:
        ids = [r["id"] for r in conn.execute("SELECT id FROM users ORDER BY id")]
        return [load_user(conn, i) for i in ids]


@router.get("/{user_id}", response_model=User)
def get_user(user_id: int):
    with db.reading() as conn:
        return load_user(conn, user_id)


@router.post("", response_model=User, status_code=201)
def create_user(data: UserCreate):
    """Sign up. New users get the fake starting balance as a ledger row."""
    try:
        with db.writing() as conn:
            user_id = db.create_user(conn, data.username.strip().lower(), data.display_name.strip())
            return load_user(conn, user_id)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Username already taken")


@router.get("/{user_id}/transactions", response_model=list[Transaction])
def list_transactions(user_id: int):
    """The user's full ledger, newest first. Adding up every amount gives their balance."""
    with db.reading() as conn:
        load_user(conn, user_id)  # 404 if the user doesn't exist
        rows = conn.execute(
            "SELECT * FROM transactions WHERE user_id = ? ORDER BY id DESC", (user_id,)
        ).fetchall()
    return [to_transaction(r) for r in rows]
