from fastapi import APIRouter, HTTPException

import database as db
from models import Bet, BetCreate, SettleBet

router = APIRouter(prefix="/bets", tags=["bets"])


@router.get("", response_model=list[Bet])
def list_bets(user_id: int | None = None):
    """All bets, or only one user's bets with ?user_id=1"""
    bets = db.bets.values()
    if user_id is not None:
        bets = [b for b in bets if b.user_id == user_id]
    return list(bets)


@router.get("/{bet_id}", response_model=Bet)
def get_bet(bet_id: int):
    bet = db.bets.get(bet_id)
    if not bet:
        raise HTTPException(404, "Bet not found")
    return bet


@router.post("", response_model=Bet, status_code=201)
def place_bet(data: BetCreate):
    user = db.users.get(data.user_id)
    if not user:
        raise HTTPException(404, "User not found")
    if user.balance < data.amount:
        raise HTTPException(400, "Not enough balance")
    user.balance -= data.amount
    bet = Bet(id=db.next_id(db.bets), **data.model_dump())
    db.bets[bet.id] = bet
    return bet


@router.post("/{bet_id}/settle", response_model=Bet)
def settle_bet(bet_id: int, data: SettleBet):
    """Mark a bet won or lost. Winners get amount x odds back."""
    bet = db.bets.get(bet_id)
    if not bet:
        raise HTTPException(404, "Bet not found")
    if bet.status != "pending":
        raise HTTPException(400, "Bet already settled")
    bet.status = data.status
    if data.status == "won":
        db.users[bet.user_id].balance += round(bet.amount * bet.odds, 2)
    return bet
