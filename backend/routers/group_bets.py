"""
Group bets: friends each put in the same buy-in on one pick.
If it wins, every member gets buy-in x odds back. Every dollar is a ledger row.
"""
from fastapi import APIRouter, Depends, HTTPException

import database as db
from admin import require_admin
from auth import current_user_id, must_be
from models import GroupBet, GroupBetCreate, JoinGroupBet, SettleBet

router = APIRouter(prefix="/group-bets", tags=["group-bets"])


def load_group(conn, group_id: int) -> GroupBet:
    row = conn.execute("SELECT * FROM group_bets WHERE id = ?", (group_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Group bet not found")
    members = [
        r["user_id"]
        for r in conn.execute(
            "SELECT user_id FROM group_bet_members WHERE group_bet_id = ? ORDER BY joined_at, user_id",
            (group_id,),
        )
    ]
    return GroupBet(
        id=row["id"], name=row["name"], creator_id=row["creator_id"], game=row["game"],
        sport=row["sport"], pick=row["pick"], odds=row["odds"],
        buy_in=db.to_dollars(row["buy_in_cents"]), members=members,
        total_amount=db.to_dollars(row["buy_in_cents"] * len(members)), status=row["status"],
    )


def add_member(conn, group_id: int, user_id: int, buy_in_cents: int) -> None:
    if not conn.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone():
        raise HTTPException(404, "User not found")
    if db.balance_cents(conn, user_id) < buy_in_cents:
        raise HTTPException(400, "Not enough balance")
    conn.execute(
        "INSERT INTO group_bet_members (group_bet_id, user_id, joined_at) VALUES (?, ?, ?)",
        (group_id, user_id, db.now()),
    )
    db.record(conn, user_id, "group_buy_in", -buy_in_cents, group_bet_id=group_id)


@router.get("", response_model=list[GroupBet])
def list_group_bets():
    with db.reading() as conn:
        ids = [r["id"] for r in conn.execute("SELECT id FROM group_bets ORDER BY id")]
        return [load_group(conn, i) for i in ids]


@router.get("/{group_id}", response_model=GroupBet)
def get_group_bet(group_id: int):
    with db.reading() as conn:
        return load_group(conn, group_id)


@router.post("", response_model=GroupBet, status_code=201)
def create_group_bet(data: GroupBetCreate, me: int = Depends(current_user_id)):
    """Log-in required. Creates the group bet. The creator joins automatically and pays the buy-in."""
    must_be(data.creator_id, me)
    buy_in = db.to_cents(data.buy_in)
    with db.writing() as conn:
        if not conn.execute("SELECT 1 FROM users WHERE id = ?", (data.creator_id,)).fetchone():
            raise HTTPException(404, "User not found")
        cur = conn.execute(
            "INSERT INTO group_bets (name, creator_id, game, sport, pick, odds, buy_in_cents, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (data.name, data.creator_id, data.game, data.sport, data.pick, data.odds, buy_in, db.now()),
        )
        group_id = cur.lastrowid
        add_member(conn, group_id, data.creator_id, buy_in)
        return load_group(conn, group_id)


@router.post("/{group_id}/join", response_model=GroupBet)
def join_group_bet(group_id: int, data: JoinGroupBet, me: int = Depends(current_user_id)):
    """Log-in required; you can only join yourself."""
    must_be(data.user_id, me)
    with db.writing() as conn:
        group = load_group(conn, group_id)
        if group.status != "pending":
            raise HTTPException(400, "Group bet already settled")
        if data.user_id in group.members:
            raise HTTPException(409, "Already a member")
        add_member(conn, group_id, data.user_id, db.to_cents(group.buy_in))
        return load_group(conn, group_id)


@router.post("/{group_id}/settle", response_model=GroupBet, dependencies=[Depends(require_admin)])
def settle_group_bet(group_id: int, data: SettleBet):
    """Admin only (see admin.py). Won: every member gets buy-in x odds as a ledger row. Lost: nobody gets anything back."""
    with db.writing() as conn:
        group = load_group(conn, group_id)
        if group.status != "pending":
            raise HTTPException(400, "Group bet already settled")
        conn.execute(
            "UPDATE group_bets SET status = ?, settled_at = ? WHERE id = ?",
            (data.status, db.now(), group_id),
        )
        if data.status == "won":
            share = round(db.to_cents(group.buy_in) * group.odds)
            for member in group.members:
                db.record(conn, member, "group_payout", share, group_bet_id=group_id, note=group.name)
        return load_group(conn, group_id)
