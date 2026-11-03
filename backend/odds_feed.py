"""
Real games, odds and scores from The Odds API (https://the-odds-api.com).

How it works
------------
1. Put your key in backend/.env:   ODDS_API_KEY=your_key_here   (never commit it)
2. GET /games calls refresh(). If the saved data is older than ODDS_REFRESH_HOURS
   (default 12), it fetches fresh odds and scores and saves them to the games table.
   Otherwise it serves what's already saved, so opening the app costs nothing.
3. With no key, the app keeps using the sample games from database.py.

Credits (free plan = 500 a month)
---------------------------------
- Odds:   1 credit per sport per call (we ask for 1 market, h2h/moneyline, in 1 region, US)
- Scores: 2 credits per sport per call (daysFrom=1, to get games that just finished).
          Skipped when no saved game in that sport has started yet.
Default: NBA + NFL, refreshed every 12 hours = about 360 credits a month at most.

Settings (all optional, in backend/.env)
----------------------------------------
ODDS_SPORTS=basketball_nba,americanfootball_nfl   which sports to pull (keys from GET /v4/sports)
ODDS_REFRESH_HOURS=12                             how old saved data can get before refetching
"""
import json
import os
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import database as db

DEFAULT_BASE_URL = "https://api.the-odds-api.com/v4"

# Feed sport key -> the league name the app shows. To add a sport, add it here
# and to ODDS_SPORTS. Exact keys are listed by GET /v4/sports/?apiKey=... (free).
LEAGUES = {
    "basketball_nba": "NBA",
    "americanfootball_nfl": "NFL",
    "baseball_mlb": "MLB",
    "icehockey_nhl": "NHL",
    "basketball_ncaab": "NCAAB",
    "americanfootball_ncaaf": "NCAAF",
    "soccer_epl": "Soccer",
}
DEFAULT_SPORTS = "basketball_nba,americanfootball_nfl"
RETRY_AFTER_FAILURE = timedelta(minutes=10)  # don't hammer the feed while it's down

_refresh_lock = threading.Lock()  # only one refresh at a time


class FeedError(Exception):
    """The feed couldn't be reached or refused the request."""


# ---------- Settings ----------

def base_url() -> str:
    """Override with ODDS_API_BASE_URL only to point at a local stand-in for testing."""
    return os.environ.get("ODDS_API_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def api_key() -> str | None:
    return os.environ.get("ODDS_API_KEY", "").strip() or None


def sports() -> list[str]:
    raw = os.environ.get("ODDS_SPORTS", DEFAULT_SPORTS)
    return [s.strip() for s in raw.split(",") if s.strip()]


def refresh_interval() -> timedelta:
    try:
        return timedelta(hours=float(os.environ.get("ODDS_REFRESH_HOURS", "12")))
    except ValueError:
        return timedelta(hours=12)


def league_for(sport_key: str) -> str:
    return LEAGUES.get(sport_key, sport_key)


# ---------- Talking to the feed ----------

def fetch_json(path: str, params: dict) -> tuple[list, int | None]:
    """
    Calls the feed and returns (data, credits_remaining).
    Tests replace this function with saved responses, so they never spend credits.
    """
    query = urllib.parse.urlencode({"apiKey": api_key(), **params})
    request = urllib.request.Request(f"{base_url()}{path}?{query}", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.load(response)
            remaining = response.headers.get("x-requests-remaining")
    except urllib.error.HTTPError as err:
        try:
            message = json.load(err).get("message", "")
        except Exception:
            message = ""
        raise FeedError(f"HTTP {err.code} {message}".strip()) from err
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as err:
        raise FeedError(f"Could not reach the feed: {err}") from err
    return data, (int(float(remaining)) if remaining not in (None, "") else None)


# ---------- Turning feed data into rows ----------

def _utc(stamp: str) -> str | None:
    """'2026-11-04T00:10:00Z' -> '2026-11-04T00:10:00+00:00', the same format the app saves."""
    try:
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_odds(events: list, sport_key: str) -> list[dict]:
    """
    Keeps each game's moneyline (h2h) from the first sportsbook that prices both teams.
    A draw price (soccer) is ignored, because the app only offers the two teams.
    Games with no usable odds are skipped.
    """
    rows = []
    for event in events:
        home, away = event.get("home_team"), event.get("away_team")
        start = _utc(event.get("commence_time"))
        if not (event.get("id") and home and away and start):
            continue
        for book in event.get("bookmakers") or []:
            market = next((m for m in book.get("markets") or [] if m.get("key") == "h2h"), None)
            prices = {o.get("name"): o.get("price") for o in (market or {}).get("outcomes") or []}
            if isinstance(prices.get(home), (int, float)) and isinstance(prices.get(away), (int, float)):
                rows.append({
                    "id": event["id"], "sport_key": sport_key, "league": league_for(sport_key),
                    "home_team": home, "away_team": away, "commence_time": start,
                    "home_odds": round(prices[home]), "away_odds": round(prices[away]),
                    "bookmaker": book.get("title") or book.get("key") or "Unknown",
                })
                break
    return rows


def _score(item: dict, team: str) -> int | None:
    for s in item.get("scores") or []:
        if s.get("name") == team:
            try:
                return int(float(s.get("score")))
            except (TypeError, ValueError):
                return None
    return None


def parse_scores(items: list) -> list[dict]:
    """Final or live scores for games the feed reports on. Upcoming games have no scores."""
    rows = []
    for item in items:
        if not item.get("id"):
            continue
        rows.append({
            "id": item["id"],
            "completed": 1 if item.get("completed") else 0,
            "home_score": _score(item, item.get("home_team")),
            "away_score": _score(item, item.get("away_team")),
        })
    return rows


# ---------- Saving to the database ----------

def save_odds(conn, rows: list[dict]) -> int:
    """Adds new games and updates odds on existing ones. Real games replace the samples."""
    stamp = db.now()
    for r in rows:
        conn.execute(
            "INSERT INTO games (id, sport_key, league, home_team, away_team, commence_time,"
            " home_odds, away_odds, bookmaker, odds_updated_at, source)"
            " VALUES (:id, :sport_key, :league, :home_team, :away_team, :commence_time,"
            " :home_odds, :away_odds, :bookmaker, :stamp, 'live')"
            " ON CONFLICT(id) DO UPDATE SET"
            " home_team = excluded.home_team, away_team = excluded.away_team,"
            " commence_time = excluded.commence_time, home_odds = excluded.home_odds,"
            " away_odds = excluded.away_odds, bookmaker = excluded.bookmaker,"
            " odds_updated_at = excluded.odds_updated_at",
            {**r, "stamp": stamp},
        )
    if rows:
        conn.execute("DELETE FROM games WHERE source = 'sample'")
    return len(rows)


def save_scores(conn, rows: list[dict]) -> int:
    """Updates scores on games we already have; ignores games we never saved."""
    stamp = db.now()
    saved = 0
    for r in rows:
        cur = conn.execute(
            "UPDATE games SET completed = :completed, home_score = :home_score,"
            " away_score = :away_score, scores_updated_at = :stamp WHERE id = :id",
            {**r, "stamp": stamp},
        )
        saved += cur.rowcount
    return saved


def _log(conn, sport_key: str, kind: str, ok: bool, saved: int = 0,
         remaining: int | None = None, error: str | None = None) -> None:
    conn.execute(
        "INSERT INTO feed_runs (sport_key, kind, fetched_at, ok, games_saved, credits_remaining, error)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (sport_key, kind, db.now(), 1 if ok else 0, saved, remaining, error),
    )


# ---------- Deciding when to call the feed ----------

def _is_due(conn, sport_key: str, kind: str, force: bool) -> bool:
    if force:
        return True
    last = conn.execute(
        "SELECT fetched_at, ok FROM feed_runs WHERE sport_key = ? AND kind = ? ORDER BY id DESC LIMIT 1",
        (sport_key, kind),
    ).fetchone()
    if last is None:
        return True
    age = datetime.now(timezone.utc) - datetime.fromisoformat(last["fetched_at"])
    return age >= (refresh_interval() if last["ok"] else RETRY_AFTER_FAILURE)


def _has_started_games(conn, sport_key: str) -> bool:
    """Scores cost credits, so only ask when a saved game in this sport has started."""
    row = conn.execute(
        "SELECT 1 FROM games WHERE sport_key = ? AND source = 'live' AND completed = 0"
        " AND commence_time <= ? LIMIT 1",
        (sport_key, db.now()),
    ).fetchone()
    return row is not None


def refresh(force: bool = False) -> dict:
    """
    Fetches odds and scores for each configured sport when they're due.
    Never raises: a failed call is logged, and the saved games keep being served.
    """
    if not api_key():
        return {"enabled": False, "message": "No ODDS_API_KEY set: serving sample games."}
    if not _refresh_lock.acquire(blocking=False):
        return {"enabled": True, "message": "A refresh is already running."}
    try:
        results = []
        for sport_key in sports():
            for kind in ("odds", "scores"):
                with db.reading() as conn:
                    due = _is_due(conn, sport_key, kind, force)
                    if kind == "scores" and due:
                        due = _has_started_games(conn, sport_key)
                if not due:
                    continue
                # Call the feed outside the database lock; save afterwards.
                try:
                    if kind == "odds":
                        data, remaining = fetch_json(
                            f"/sports/{sport_key}/odds/",
                            {"regions": "us", "markets": "h2h", "oddsFormat": "american"},
                        )
                        rows = parse_odds(data, sport_key)
                        with db.writing() as conn:
                            saved = save_odds(conn, rows)
                            _log(conn, sport_key, kind, True, saved, remaining)
                    else:
                        data, remaining = fetch_json(f"/sports/{sport_key}/scores/", {"daysFrom": 1})
                        with db.writing() as conn:
                            saved = save_scores(conn, parse_scores(data))
                            _log(conn, sport_key, kind, True, saved, remaining)
                    results.append({"sport": sport_key, "kind": kind, "ok": True, "saved": saved,
                                    "credits_remaining": remaining})
                except FeedError as err:
                    with db.writing() as conn:
                        _log(conn, sport_key, kind, False, error=str(err))
                    results.append({"sport": sport_key, "kind": kind, "ok": False, "error": str(err)})
        return {"enabled": True, "results": results}
    finally:
        _refresh_lock.release()


def status() -> dict:
    """What the feed is set to and how its last calls went."""
    with db.reading() as conn:
        runs = conn.execute(
            "SELECT sport_key, kind, fetched_at, ok, games_saved, credits_remaining, error"
            " FROM feed_runs ORDER BY id DESC LIMIT 10"
        ).fetchall()
        counts = conn.execute("SELECT source, COUNT(*) AS n FROM games GROUP BY source").fetchall()
    return {
        "enabled": api_key() is not None,
        "sports": sports(),
        "refresh_hours": refresh_interval().total_seconds() / 3600,
        "games": {r["source"]: r["n"] for r in counts},
        "recent_calls": [dict(r) for r in runs],
    }
