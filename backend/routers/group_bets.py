from fastapi import APIRouter, HTTPException

import database as db
from models import GroupBet, GroupBetCreate, JoinGroupBet, SettleBet

router = APIRouter(prefix="/group-bets", tags=["group bets"])


def _charge(user_id: int, amount: float):
    user = db.users.get(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    if user.balance < amount:
        raise HTTPException(400, "Not enough balance")
    user.balance -= amount


@router.get("", response_model=list[GroupBet])
def list_group_bets():
    return list(db.group_bets.values())


@router.get("/{group_id}", response_model=GroupBet)
def get_group_bet(group_id: int):
    group = db.group_bets.get(group_id)
    if not group:
        raise HTTPException(404, "Group bet not found")
    return group


@router.post("", response_model=GroupBet, status_code=201)
def create_group_bet(data: GroupBetCreate):
    """Creator starts the group and pays the first buy-in."""
    _charge(data.creator_id, data.buy_in)
    group = GroupBet(
        id=db.next_id(db.group_bets),
        members=[data.creator_id],
        total_amount=data.buy_in,
        **data.model_dump(),
    )
    db.group_bets[group.id] = group
    return group


@router.post("/{group_id}/join", response_model=GroupBet)
def join_group_bet(group_id: int, data: JoinGroupBet):
    group = db.group_bets.get(group_id)
    if not group:
        raise HTTPException(404, "Group bet not found")
    if group.status != "pending":
        raise HTTPException(400, "Group bet is closed")
    if data.user_id in group.members:
        raise HTTPException(400, "Already in this group")
    _charge(data.user_id, group.buy_in)
    group.members.append(data.user_id)
    group.total_amount += group.buy_in
    return group


@router.post("/{group_id}/settle", response_model=GroupBet)
def settle_group_bet(group_id: int, data: SettleBet):
    """If the group wins, the payout is split evenly between members."""
    group = db.group_bets.get(group_id)
    if not group:
        raise HTTPException(404, "Group bet not found")
    if group.status != "pending":
        raise HTTPException(400, "Already settled")
    group.status = data.status
    if data.status == "won":
        share = round(group.total_amount * group.odds / len(group.members), 2)
        for uid in group.members:
            db.users[uid].balance += share
    return group
