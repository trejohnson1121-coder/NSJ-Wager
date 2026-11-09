"""Games and odds for the app. Real ones come from the sports data feed (odds_feed.py)."""
from fastapi import APIRouter, Depends, HTTPException

import database as db
import odds_feed
from admin import require_admin
from models import Game

router = APIRouter(prefix="/games", tags=["games"])


def to_game(row) -> Game:
    return Game(
        id=row["id"], league=row["league"], sport_key=row["sport_key"],
        home_team=row["home_team"], away_team=row["away_team"], commence_time=row["commence_time"],
        home_odds=row["home_odds"], away_odds=row["away_odds"], bookmaker=row["bookmaker"],
        odds_updated_at=row["odds_updated_at"], completed=bool(row["completed"]),
        home_score=row["home_score"], away_score=row["away_score"], source=row["source"],
    )


@router.get("", response_model=list[Game])
def list_games(league: str | None = None, include_started: bool = False):
    """
    Games you can bet on, soonest first. Refreshes from the feed first if the
    saved data is old (see odds_feed.py); otherwise serves what's saved.

    Betting closes when a game starts, like a real sportsbook, so games that
    have started or finished are left out. ?include_started=true shows them
    too, with scores. Sample games always show. Filter with ?league=NBA.
    """
    odds_feed.refresh()
    sql = "SELECT * FROM games WHERE home_odds IS NOT NULL AND away_odds IS NOT NULL"
    args: list = []
    if league:
        sql += " AND league = ?"
        args.append(league)
    if not include_started:
        sql += " AND completed = 0 AND (source = 'sample' OR commence_time > ?)"
        args.append(db.now())
    sql += " ORDER BY commence_time, id"
    with db.reading() as conn:
        rows = conn.execute(sql, args).fetchall()
    return [to_game(r) for r in rows]


@router.post("/refresh", dependencies=[Depends(require_admin)])
def refresh_games():
    """Admin only (see admin.py). Fetches from the feed right now, even if the saved data is fresh. Uses credits."""
    return odds_feed.refresh(force=True)


@router.get("/status")
def feed_status():
    """Whether the feed is on, which sports it pulls, and how the last calls went."""
    return odds_feed.status()


@router.get("/{game_id}", response_model=Game)
def get_game(game_id: str):
    with db.reading() as conn:
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Game not found")
    return to_game(row)
