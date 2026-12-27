"""Real games, odds and players for the app (espn_feed.py and odds_feed.py)."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

import database as db
import espn_feed
import odds_feed
import settlement
import stats
from admin import require_admin
from auth import current_user_id
from models import Game, Insights, PlayerProps, TeamPlayers

router = APIRouter(prefix="/games", tags=["games"])


# With no score yet, a started game is assumed to be on for about this long.
USUAL_LENGTH = timedelta(hours=3)


def _ago(length: timedelta) -> str:
    return (datetime.now(timezone.utc) - length).isoformat(timespec="seconds")


def _state(row) -> str:
    if row["completed"]:
        return "post"
    if (row["state"] or "pre") == "pre" and _ago(USUAL_LENGTH) < row["commence_time"] <= db.now():
        return "in"  # started, but no feed has reported on it yet
    return row["state"] or "pre"


def to_game(row) -> Game:
    return Game(
        id=row["id"], league=row["league"], sport_key=row["sport_key"],
        home_team=row["home_team"], away_team=row["away_team"], commence_time=row["commence_time"],
        home_odds=row["home_odds"], away_odds=row["away_odds"], bookmaker=row["bookmaker"],
        odds_updated_at=row["odds_updated_at"], completed=bool(row["completed"]),
        home_score=row["home_score"], away_score=row["away_score"], state=_state(row), status_detail=row["status_detail"],
        scores_updated_at=row["scores_updated_at"],
    )


@router.get("", response_model=list[Game])
def list_games(league: str | None = None, include_started: bool = False):
    """
    Games you can bet on, soonest first. Refreshes from the feed first if the
    saved data is old (see odds_feed.py); otherwise serves what's saved.

    Betting closes when a game starts, like a real sportsbook, so games that
    have started or finished are left out. ?include_started=true shows them
    too, with scores. Filter with ?league=NBA.
    """
    espn_feed.refresh()
    odds_feed.refresh()
    settlement.settle_finished()
    sql = "SELECT * FROM games WHERE home_odds IS NOT NULL AND away_odds IS NOT NULL"
    args: list = []
    if league:
        sql += " AND league = ?"
        args.append(league)
    if not include_started:
        sql += " AND completed = 0 AND COALESCE(state, 'pre') = 'pre' AND commence_time > ?"
        args.append(db.now())
    sql += " ORDER BY commence_time, id"
    with db.reading() as conn:
        rows = conn.execute(sql, args).fetchall()
    return [to_game(r) for r in rows]


@router.get("/live", response_model=list[Game])
def live_games():
    """Games being played right now, with the score and clock. Betting on them is closed."""
    espn_feed.refresh()
    odds_feed.refresh()  # scores the games ESPN isn't covering
    settlement.settle_finished()
    with db.reading() as conn:
        rows = conn.execute(
            "SELECT * FROM games WHERE commence_time > ? AND commence_time <= ? ORDER BY commence_time, id",
            (_ago(espn_feed.MAX_GAME_LENGTH), db.now()),
        ).fetchall()
    return [g for g in map(to_game, rows) if g.state == "in"]


@router.post("/refresh", dependencies=[Depends(require_admin)])
def refresh_games():
    """Admin only (see admin.py). Fetches from the feed right now, even if the saved data is fresh. Uses credits."""
    espn_feed.refresh(force=True)
    return odds_feed.refresh(force=True)


@router.get("/status")
def feed_status():
    """Whether the feeds are on, which sports they pull, and how the last calls went."""
    return {**odds_feed.status(), "espn": espn_feed.status(), "stats": stats.status()}


def _saved_game(game_id: str):
    with db.reading() as conn:
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Game not found")
    return row


@router.get("/{game_id}", response_model=Game)
def get_game(game_id: str):
    espn_feed.refresh()
    return to_game(_saved_game(game_id))


@router.get("/{game_id}/players", response_model=list[TeamPlayers])
def game_players(game_id: str):
    """
    Both teams' players (away first). From ESPN when it's available, with stats during the game;
    otherwise everyone who played lately, with last-five averages.
    """
    game = _saved_game(game_id)
    if game["espn_id"]:
        try:
            return espn_feed.players_for(game)
        except espn_feed.EspnError:
            pass
    with db.reading() as conn:
        teams = stats.team_players(conn, game)
    if not teams:
        raise HTTPException(404, "Players aren't available for this game yet")
    return teams


@router.get("/{game_id}/props", response_model=PlayerProps)
def game_props(game_id: str, _me: int = Depends(current_user_id)):
    """Log-in required, because it can spend Odds API credits. Real player over/unders."""
    game = _saved_game(game_id)
    found = odds_feed.props_for(game)
    with db.reading() as conn:
        return {**found, "props": [{**p, "trend": stats.prop_trend(conn, game, p)} for p in found["props"]]}


@router.get("/{game_id}/insights", response_model=Insights)
def game_insights(game_id: str):
    """Both teams' last five games, and our estimate of who wins."""
    with db.reading() as conn:
        return stats.insights(conn, _saved_game(game_id))
