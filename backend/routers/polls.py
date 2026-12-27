"""Who do you think wins? One vote per person per game, changeable until it starts."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

import database as db
from auth import adult_user_id, current_user_id
from models import Poll, Vote

router = APIRouter(tags=["polls"])

COUNTS = (
    "SELECT game_id, SUM(side = 'home') AS home, SUM(side = 'away') AS away,"
    " MAX(CASE WHEN user_id = :me THEN side END) AS mine FROM poll_votes"
)


@router.get("/polls", response_model=list[Poll])
def list_polls(me: int = Depends(current_user_id)):
    """Vote counts for current and upcoming games. Games nobody has voted on are left out."""
    recent = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat(timespec="seconds")
    with db.reading() as conn:
        rows = conn.execute(
            f"{COUNTS} WHERE game_id IN (SELECT id FROM games WHERE commence_time > :recent) GROUP BY game_id",
            {"me": me, "recent": recent}).fetchall()
    return [Poll(**dict(r)) for r in rows]


@router.post("/games/{game_id}/vote", response_model=Poll)
def vote(game_id: str, data: Vote, me: int = Depends(adult_user_id)):
    with db.writing() as conn:
        game = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not game:
            raise HTTPException(404, "Game not found")
        if game["commence_time"] <= db.now() or game["completed"] or (game["state"] or "pre") != "pre":
            raise HTTPException(400, "Voting closed when the game started")
        conn.execute(
            "INSERT INTO poll_votes (game_id, user_id, side, voted_at) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(game_id, user_id) DO UPDATE SET side = excluded.side, voted_at = excluded.voted_at",
            (game_id, me, data.side, db.now()))
        row = conn.execute(f"{COUNTS} WHERE game_id = :game GROUP BY game_id", {"me": me, "game": game_id}).fetchone()
    return Poll(**dict(row))
