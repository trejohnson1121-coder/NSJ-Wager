"""
Real odds, including PLAYER odds, from The Odds API (https://the-odds-api.com).

Live scores, rosters and game odds also come free from ESPN (espn_feed.py). This feed
adds the sportsbook lines on players, which ESPN doesn't have.

How it works
------------
1. Put your key in backend/.env:   ODDS_API_KEY=your_key_here   (never commit it)
2. GET /games calls refresh(). If the saved data is older than ODDS_REFRESH_HOURS
   (default 12), it fetches fresh odds and scores and saves them to the games table.
   Otherwise it serves what's already saved, so opening the app costs nothing.
3. With no key, games and odds still come from ESPN; player odds are switched off.
4. GET /games/{id}/props calls props_for(), only when someone opens a game.

Credits (free plan = 500 a month)
---------------------------------
- Odds:   1 credit per sport per call (we ask for 1 market, h2h/moneyline, in 1 region, US)
- Live scores: 1 credit per sport per call. Only used when ESPN isn't scoring a game that
          is on: every 30 minutes, at most 8 a day.
- Final scores: 2 credits per sport per call. Only used when a bet is waiting on a game that
          should be over. They share the daily scores limit, and live scores leave room for them.
- Player odds: 1 credit per stat per game (3 stats = 3 credits), saved for 6 hours
          and shared by every user, with a daily limit.
Default: odds about 120 a month, plus player odds at most 12 a day (360) while ESPN works,
or scores 8 a day (240) and player odds 4 a day (120) while it doesn't. Both stay under 500.

Settings (all optional, in backend/.env)
----------------------------------------
ODDS_SPORTS=basketball_nba,americanfootball_nfl   which sports to pull (keys from GET /v4/sports)
ODDS_REFRESH_HOURS=12                             how old saved data can get before refetching
PROPS_DAILY_CREDITS=                              most credits a day for player odds (blank: 12, or 4 without ESPN)
SCORES_DAILY_CREDITS=8                            most credits a day to spend on live and final scores
"""
import json
import os
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import database as db
import espn_feed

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

LIVE_SCORES_EVERY = timedelta(minutes=30)
# Games ESPN isn't keeping up to date, so this feed may score them.
NOT_ON_ESPN = "(espn_id IS NULL OR COALESCE(scores_updated_at, '') < :stale)"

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

def fetch_json(path: str, params: dict) -> tuple[list | dict, int | None]:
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

def parse_odds(events: list, sport_key: str) -> list[dict]:
    """
    Keeps each game's moneyline (h2h) from the first sportsbook that prices both teams.
    A draw price (soccer) is ignored, because the app only offers the two teams.
    Games with no usable odds are skipped.
    """
    rows = []
    for event in events:
        home, away = event.get("home_team"), event.get("away_team")
        start = db.utc_stamp(event.get("commence_time"))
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
            "live": 1 if item.get("scores") and not item.get("completed") else 0,
            "home_score": _score(item, item.get("home_team")),
            "away_score": _score(item, item.get("away_team")),
        })
    return rows


# ---------- Saving to the database ----------

def save_odds(conn, rows: list[dict]) -> int:
    """Adds new games and updates odds on existing ones, including games ESPN saved first."""
    stamp = db.now()
    for r in rows:
        saved = conn.execute("SELECT id FROM games WHERE odds_event_id = ?", (r["id"],)).fetchone()
        game_id = saved["id"] if saved else db.find_game(
            conn, r["sport_key"], r["home_team"], r["away_team"], r["commence_time"]) or r["id"]
        conn.execute(
            "INSERT INTO games (id, sport_key, league, home_team, away_team, commence_time,"
            " home_odds, away_odds, bookmaker, odds_updated_at, odds_event_id)"
            " VALUES (:game_id, :sport_key, :league, :home_team, :away_team, :commence_time,"
            " :home_odds, :away_odds, :bookmaker, :stamp, :id)"
            " ON CONFLICT(id) DO UPDATE SET"
            " odds_event_id = excluded.odds_event_id,"
            # A rescheduled game: follow the new time, unless ESPN is tracking it.
            " commence_time = CASE WHEN games.espn_id IS NULL THEN excluded.commence_time ELSE games.commence_time END,"
            " home_odds = excluded.home_odds,"
            " away_odds = excluded.away_odds, bookmaker = excluded.bookmaker,"
            " odds_updated_at = excluded.odds_updated_at",
            {**r, "game_id": game_id, "stamp": stamp},
        )
    return len(rows)


def _stale() -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=20)).isoformat(timespec="seconds")


def save_scores(conn, rows: list[dict], sport_key: str) -> int:
    """
    Updates scores on games we already have; ignores games we never saved.
    The feed lists live and upcoming games, so a started game that's missing is over.
    """
    stamp = db.now()
    saved = 0
    for r in rows:
        cur = conn.execute(
            "UPDATE games SET completed = :completed, home_score = :home_score,"
            " away_score = :away_score, scores_updated_at = :stamp, status_detail = NULL,"
            " state = CASE WHEN :completed THEN 'post' WHEN :live THEN 'in' ELSE state END"
            f" WHERE odds_event_id = :id AND {NOT_ON_ESPN}",
            {**r, "stamp": stamp, "stale": _stale()},
        )
        saved += cur.rowcount
    listed = {r["id"] for r in rows}
    for game in conn.execute(
        "SELECT id, odds_event_id FROM games WHERE sport_key = :sport AND state = 'in'"
        f" AND odds_event_id IS NOT NULL AND {NOT_ON_ESPN}", {"sport": sport_key, "stale": _stale()},
    ).fetchall():
        if game["odds_event_id"] not in listed:
            conn.execute("UPDATE games SET state = 'post' WHERE id = ?", (game["id"],))
    return saved


def _log(conn, sport_key: str, kind: str, ok: bool, saved: int = 0,
         remaining: int | None = None, error: str | None = None, credits: int = 1) -> None:
    conn.execute(
        "INSERT INTO feed_runs (sport_key, kind, fetched_at, ok, games_saved, credits_remaining, error, credits)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (sport_key, kind, db.now(), 1 if ok else 0, saved, remaining, error, credits),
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
    if not last["ok"]:
        return age >= RETRY_AFTER_FAILURE
    if kind == "scores":
        return age >= LIVE_SCORES_EVERY and (
            scores_spent_today(conn) + 1 + FINALS_COST * len(_awaiting(conn, likely_over=False)) <= scores_daily_limit())
    return age >= refresh_interval()


def scores_daily_limit() -> int:
    try:
        return int(os.environ.get("SCORES_DAILY_CREDITS") or 8)
    except ValueError:
        return 8


def _midnight() -> str:
    return datetime.now(timezone.utc).replace(hour=0, minute=0, second=0).isoformat(timespec="seconds")


def scores_spent_today(conn) -> int:
    return conn.execute(
        "SELECT COALESCE(SUM(credits), 0) FROM feed_runs WHERE kind = 'scores' AND ok = 1 AND fetched_at >= ?", (_midnight(),)
    ).fetchone()[0]


def _has_started_games(conn, sport_key: str) -> bool:
    """Scores cost credits, so only ask when a saved game in this sport has started."""
    row = conn.execute(
        "SELECT 1 FROM games WHERE sport_key = :sport AND completed = 0 AND COALESCE(state, 'pre') != 'post'"
        f" AND commence_time <= :now AND commence_time > :oldest AND {NOT_ON_ESPN} LIMIT 1",
        {"sport": sport_key, "now": db.now(), "stale": _stale(),
         "oldest": (datetime.now(timezone.utc) - espn_feed.MAX_GAME_LENGTH).isoformat(timespec="seconds")},
    ).fetchone()
    return row is not None


def refresh(force: bool = False) -> dict:
    """
    Fetches odds and scores for each configured sport when they're due.
    Never raises: a failed call is logged, and the saved games keep being served.
    """
    if not api_key():
        return {"enabled": False, "message": "No ODDS_API_KEY set: games come from ESPN, player odds are off."}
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
                        data, remaining = fetch_json(f"/sports/{sport_key}/scores/", {})
                        with db.writing() as conn:
                            saved = save_scores(conn, parse_scores(data), sport_key)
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


# ---------- Final scores, for settling bets ----------

FINALS_COST = 2
FINALS_DAYS = 3  # the furthest back the feed goes
FINALS_EVERY = timedelta(minutes=30)
# When a game is probably over. Asking sooner would waste credits.
USUALLY_OVER = {"basketball_nba": timedelta(hours=2, minutes=40)}
USUALLY_OVER_DEFAULT = timedelta(hours=3, minutes=25)


def _awaiting(conn, likely_over: bool) -> list[str]:
    """
    Sports with a pending team bet on a game that isn't final but is probably over, or
    (likely_over=False) is on now or starts within 12 hours, so credits can be kept for it.
    """
    now = datetime.now(timezone.utc)
    found = []
    for sport_key in sports():
        wait = USUALLY_OVER.get(sport_key, USUALLY_OVER_DEFAULT) if likely_over else -timedelta(hours=12)
        if conn.execute(
            "SELECT 1 FROM bet_legs l JOIN games g ON g.id = l.game_id"
            " LEFT JOIN bets b ON b.id = l.bet_id LEFT JOIN group_bets gb ON gb.id = l.group_bet_id"
            " WHERE g.sport_key = ? AND l.market = 'moneyline' AND l.result IS NULL"
            " AND COALESCE(b.status, gb.status) = 'pending' AND g.completed = 0"
            " AND g.commence_time <= ? AND g.commence_time > ? LIMIT 1",
            (sport_key, (now - wait).isoformat(timespec="seconds"),
             (now - timedelta(days=FINALS_DAYS)).isoformat(timespec="seconds")),
        ).fetchone():
            found.append(sport_key)
    return found


def sports_awaiting_finals(likely_over: bool = True) -> list[str]:
    with db.reading() as conn:
        return _awaiting(conn, likely_over)


def refresh_finals() -> None:
    """Gets final scores for games that bets are waiting on. Never raises for a feed problem."""
    if not api_key():
        return
    with _refresh_lock:
        for sport_key in sports_awaiting_finals():
            with db.reading() as conn:
                last = conn.execute(
                    "SELECT fetched_at FROM feed_runs WHERE sport_key = ? AND kind = 'scores' AND credits = ?"
                    " ORDER BY id DESC LIMIT 1", (sport_key, FINALS_COST)).fetchone()
                too_soon = last and datetime.now(timezone.utc) - datetime.fromisoformat(
                    last["fetched_at"]) < FINALS_EVERY
                if too_soon or scores_spent_today(conn) + FINALS_COST > scores_daily_limit():
                    continue
            try:
                data, remaining = fetch_json(f"/sports/{sport_key}/scores/", {"daysFrom": FINALS_DAYS})
                with db.writing() as conn:
                    saved = save_scores(conn, parse_scores(data), sport_key)
                    _log(conn, sport_key, "scores", True, saved, remaining, credits=FINALS_COST)
            except FeedError as err:
                with db.writing() as conn:
                    _log(conn, sport_key, "scores", False, error=str(err), credits=FINALS_COST)


# ---------- Player odds ----------

PROP_MARKETS = {
    "basketball_nba": {"player_points": "Points", "player_rebounds": "Rebounds", "player_assists": "Assists"},
    "americanfootball_nfl": {"player_pass_yds": "Passing Yards", "player_rush_yds": "Rushing Yards",
                             "player_reception_yds": "Receiving Yards"},
}
PROPS_MAX_AGE = timedelta(hours=6)

_props_lock = threading.Lock()  # so two people opening one game don't pay twice


def props_daily_limit() -> int:
    # While ESPN is down, live scores need some of the credits too.
    default = 12 if espn_feed.working() else 4
    try:
        return int(os.environ.get("PROPS_DAILY_CREDITS") or default)
    except ValueError:
        return default


def props_spent_today(conn) -> int:
    return conn.execute(
        "SELECT COALESCE(SUM(credits), 0) FROM prop_calls WHERE fetched_at >= ?", (_midnight(),)
    ).fetchone()[0]


def parse_props(event: dict, sport_key: str) -> list[dict]:
    """One over/under per player and stat, from the first sportsbook that prices both sides."""
    names, found = PROP_MARKETS[sport_key], {}
    for book in event.get("bookmakers") or []:
        for market in book.get("markets") or []:
            key = market.get("key")
            if key not in names:
                continue
            lines: dict[tuple, dict] = {}
            for o in market.get("outcomes") or []:
                player, point, price = o.get("description"), o.get("point"), o.get("price")
                if player and isinstance(point, (int, float)) and isinstance(price, (int, float)):
                    lines.setdefault((player, point), {})[o.get("name")] = round(price)
            for (player, point), sides in lines.items():
                if "Over" in sides and "Under" in sides:
                    found.setdefault((key, player), {
                        "id": f"{key}-{player}", "player": player, "stat": names[key], "line": point,
                        "over_odds": sides["Over"], "under_odds": sides["Under"],
                        "bookmaker": book.get("title") or "Unknown",
                    })
    order = list(names)
    return [found[k] for k in sorted(found, key=lambda k: (order.index(k[0]), -found[k]["line"], k[1]))]


def props_for(game) -> dict:
    """{"props": [...], "message": why there are none}. Only real lines, never made-up ones."""
    def nothing(message: str) -> dict:
        return {"props": [], "message": message}

    if game["commence_time"] <= db.now() or game["state"] in ("in", "post"):
        return nothing("Player betting closes when the game starts.")
    if game["sport_key"] not in PROP_MARKETS:
        return nothing("Player odds aren't available for this sport.")
    with _props_lock:
        with db.reading() as conn:
            saved = conn.execute(
                "SELECT fetched_at, props FROM prop_calls WHERE game_id = ? ORDER BY id DESC LIMIT 1", (game["id"],)
            ).fetchone()
            spent = props_spent_today(conn)
        if saved:
            props = json.loads(saved["props"])
            age = datetime.now(timezone.utc) - datetime.fromisoformat(saved["fetched_at"])
            # An empty answer is free and lines get posted later, so look again sooner.
            if age < (PROPS_MAX_AGE if props else timedelta(minutes=15)):
                return {"props": props, "message": None if props else "No player odds posted for this game yet."}
        if not api_key():
            return nothing("Player odds aren't turned on yet.")
        if not game["odds_event_id"]:
            return nothing("No player odds posted for this game yet.")
        markets = PROP_MARKETS[game["sport_key"]]
        if spent + len(markets) > props_daily_limit():
            return nothing("Today's limit for loading player odds has been reached. Try again tomorrow.")
        try:
            event, _ = fetch_json(
                f"/sports/{game['sport_key']}/events/{game['odds_event_id']}/odds",
                {"regions": "us", "markets": ",".join(markets), "oddsFormat": "american"},
            )
        except FeedError:
            return nothing("Player odds couldn't be loaded. Try again in a few minutes.")
        props = parse_props(event, game["sport_key"])
        # Billed per stat that came back; empty answers are free.
        credits = len({m.get("key") for b in event.get("bookmakers") or [] for m in b.get("markets") or []})
        with db.writing() as conn:
            conn.execute("INSERT INTO prop_calls (game_id, fetched_at, credits, props) VALUES (?, ?, ?, ?)",
                         (game["id"], db.now(), credits, json.dumps(props)))
    return {"props": props, "message": None if props else "No player odds posted for this game yet."}


def status() -> dict:
    """What the feed is set to and how its last calls went."""
    with db.reading() as conn:
        runs = conn.execute(
            "SELECT sport_key, kind, fetched_at, ok, games_saved, credits_remaining, error"
            " FROM feed_runs ORDER BY id DESC LIMIT 10"
        ).fetchall()
        games = conn.execute("SELECT COUNT(*) FROM games").fetchone()[0]
        spent = props_spent_today(conn)
        scores_today = scores_spent_today(conn)
    return {
        "enabled": api_key() is not None,
        "sports": sports(),
        "refresh_hours": refresh_interval().total_seconds() / 3600,
        "games": games,
        "scores_credits_today": scores_today,
        "player_odds_credits_today": spent,
        "player_odds_daily_limit": props_daily_limit(),
        "recent_calls": [dict(r) for r in runs],
    }
