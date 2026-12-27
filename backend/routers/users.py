from fastapi import APIRouter, Depends, HTTPException

import database as db
from auth import age_confirmed, current_user_id, must_be
from models import PublicUser, Transaction, User

router = APIRouter(prefix="/users", tags=["users"])


def load_user(conn, user_id: int) -> User:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise HTTPException(404, "User not found")
    return User(
        id=row["id"], username=row["username"], display_name=row["display_name"],
        balance=db.to_dollars(db.balance_cents(conn, user_id)),  # always from the ledger
        age_confirmed=age_confirmed(row),
    )


def to_transaction(row) -> Transaction:
    return Transaction(
        id=row["id"], user_id=row["user_id"], type=row["type"],
        amount=db.to_dollars(row["amount_cents"]), bet_id=row["bet_id"],
        group_bet_id=row["group_bet_id"], note=row["note"], created_at=row["created_at"],
    )


@router.get("", response_model=list[PublicUser])
def list_users(_me: int = Depends(current_user_id)):
    """Log-in required. Names only (for group bets): balances are private."""
    with db.reading() as conn:
        return [PublicUser(id=r["id"], username=r["username"], display_name=r["display_name"])
                for r in conn.execute("SELECT * FROM users ORDER BY id")]


@router.get("/{user_id}", response_model=User)
def get_user(user_id: int, me: int = Depends(current_user_id)):
    """Your own account only."""
    must_be(user_id, me)
    with db.reading() as conn:
        return load_user(conn, user_id)


# Sign-up moved to POST /auth/signup (routers/auth.py), which also sets a password.


@router.get("/{user_id}/transactions", response_model=list[Transaction])
def list_transactions(user_id: int, me: int = Depends(current_user_id)):
    """Your full ledger, newest first (log-in required, your own only). Adding up every amount gives the balance."""
    must_be(user_id, me)
    with db.reading() as conn:
        load_user(conn, user_id)  # 404 if the user doesn't exist
        rows = conn.execute(
            "SELECT * FROM transactions WHERE user_id = ? ORDER BY id DESC", (user_id,)
        ).fetchall()
    return [to_transaction(r) for r in rows]
