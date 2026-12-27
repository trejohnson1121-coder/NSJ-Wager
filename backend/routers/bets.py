from fastapi import APIRouter, Depends, HTTPException

import database as db
import settlement
from admin import require_admin
from auth import adult_user_id, current_user_id, must_be
from models import Bet, BetCreate, SettleBet

router = APIRouter(prefix="/bets", tags=["bets"])


def to_bet(row) -> Bet:
    return Bet(
        id=row["id"], user_id=row["user_id"], game=row["game"], sport=row["sport"],
        pick=row["pick"], amount=db.to_dollars(row["amount_cents"]), odds=row["odds"],
        status=settlement.shown_status(row),
    )


@router.get("", response_model=list[Bet])
def list_bets(user_id: int | None = None, me: int = Depends(current_user_id)):
    """Your own bets. (?user_id= is optional, and has to be you.)"""
    must_be(me if user_id is None else user_id, me)
    with db.reading() as conn:
        rows = conn.execute("SELECT * FROM bets WHERE user_id = ? ORDER BY id", (me,)).fetchall()
    return [to_bet(r) for r in rows]


@router.get("/{bet_id}", response_model=Bet)
def get_bet(bet_id: int, me: int = Depends(current_user_id)):
    with db.reading() as conn:
        row = conn.execute("SELECT * FROM bets WHERE id = ?", (bet_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Bet not found")
    must_be(row["user_id"], me)
    return to_bet(row)


@router.post("", response_model=Bet, status_code=201)
def place_bet(data: BetCreate, me: int = Depends(adult_user_id)):
    """
    Log-in required. Saves the bet and takes the stake out of the balance, as one all-or-nothing step.
    With `picks`, the server uses its own odds and the bet settles itself when the games are final.
    """
    must_be(data.user_id, me)
    stake = db.to_cents(data.amount)
    with db.writing() as conn:
        if not conn.execute("SELECT 1 FROM users WHERE id = ?", (data.user_id,)).fetchone():
            raise HTTPException(404, "User not found")
        if db.balance_cents(conn, data.user_id) < stake:
            raise HTTPException(400, "Not enough balance")
        real = settlement.check_picks(conn, data.picks, data.odds) if data.picks else {**data.model_dump(), "legs": []}
        cur = conn.execute(
            "INSERT INTO bets (user_id, game, sport, pick, amount_cents, odds, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (data.user_id, real["game"], real["sport"], real["pick"], stake, real["odds"], db.now()),
        )
        bet_id = cur.lastrowid
        settlement.save_legs(conn, real["legs"], bet_id=bet_id)
        db.record(conn, data.user_id, "bet_stake", -stake, bet_id=bet_id, note=real["pick"])
        row = conn.execute("SELECT * FROM bets WHERE id = ?", (bet_id,)).fetchone()
    return to_bet(row)


@router.post("/{bet_id}/settle", response_model=Bet, dependencies=[Depends(require_admin)])
def settle_bet(bet_id: int, data: SettleBet):
    """Admin only (see admin.py). Mark a bet won or lost. Winners get stake x odds back as a ledger row."""
    with db.writing() as conn:
        bet = conn.execute("SELECT * FROM bets WHERE id = ?", (bet_id,)).fetchone()
        if not bet:
            raise HTTPException(404, "Bet not found")
        if bet["status"] != "pending":
            raise HTTPException(400, "Bet already settled")
        settlement.pay_bet(conn, bet, data.status)
        row = conn.execute("SELECT * FROM bets WHERE id = ?", (bet_id,)).fetchone()
    return to_bet(row)
