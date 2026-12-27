"""
Live games, scores and players from ESPN's public JSON feed. No API key, no credits.

What it gives us
----------------
- Which NBA and NFL games are on right now, with score, quarter and clock
- Upcoming games with real DraftKings moneylines (so real odds work with no key)
- Every player on both teams, plus their stats once the game starts

ESPN doesn't publish docs or promises for this feed, so a field could change without
warning. Everything here reads fields defensively, and a failed call never breaks the
app: it is remembered in status(), and the games already saved keep being served.

Real sportsbook PLAYER odds come from The Odds API instead (see odds_feed.py).
"""
import json
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import database as db

# Says honestly who is calling. If ESPN refuses anyway, we accept that and use odds_feed.py.
USER_AGENT = "NSJ-Wager/1.0 (student project; https://github.com/trejohnson1121-coder/NSJ-Wager)"
BASE_URL = "https://site.api.espn.com/apis/site/v2/sports"

# our sport key -> (ESPN path, league name the app shows)
SPORTS = {
    "basketball_nba": ("basketball/nba", "NBA"),
    "americanfootball_nfl": ("football/nfl", "NFL"),
}

LIVE_SECONDS = 45            # how often to refetch while a game is on
IDLE_SECONDS = 10 * 60       # ...and when nothing is on
ROSTER_SECONDS = 6 * 60 * 60
MAX_GAME_LENGTH = timedelta(hours=6)  # a "live" game older than this is stale data

_refresh_lock = threading.Lock()
_last_try: dict[str, float] = {}        # sport key -> when we last called
_last_error: dict[str, str | None] = {}
_cache: dict[str, tuple[float, dict]] = {}  # rosters and box scores


class EspnError(Exception):
    """ESPN couldn't be reached or sent something unreadable."""


def fetch_json(path: str) -> dict:
    """Calls ESPN. Tests replace this function with saved responses."""
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    request = urllib.request.Request(f"{BASE_URL}/{path}", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            data = json.load(response)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as err:
        raise EspnError(f"ESPN request failed: {err}") from err
    if not isinstance(data, dict):
        raise EspnError("ESPN sent an unexpected response")
    return data


def reset() -> None:
    """Forgets cached data (used by tests)."""
    _last_try.clear()
    _last_error.clear()
    _cache.clear()


# ---------- Reading ESPN's fields ----------

def _american(value) -> int | None:
    """'+340' -> 340, '-434' -> -434, 'EVEN' -> 100, 'OFF' or missing -> None."""
    if isinstance(value, str) and value.strip().upper() == "EVEN":
        return 100
    try:
        number = round(float(value))
    except (TypeError, ValueError, OverflowError):
        return None
    return number if abs(number) >= 100 else None


def _int(value) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return None


def _moneyline(competition: dict) -> tuple[int | None, int | None, str | None]:
    """(home, away, sportsbook) from the first book that prices both teams."""
    for book in competition.get("odds") or []:
        line = (book or {}).get("moneyline") or {}
        prices = [
            _american((((line.get(side) or {}).get("close")) or {}).get("odds")) for side in ("home", "away")
        ]
        if None not in prices:
            return prices[0], prices[1], (book.get("provider") or {}).get("name") or "ESPN"
    return None, None, None


def parse_scoreboard(data: dict, sport_key: str) -> list[dict]:
    rows = []
    for event in data.get("events") or []:
        competition = (event.get("competitions") or [{}])[0]
        sides = {c.get("homeAway"): c for c in competition.get("competitors") or []}
        home, away = sides.get("home"), sides.get("away")
        start = db.utc_stamp(event.get("date"))
        if not (event.get("id") and home and away and start):
            continue
        home_team, away_team = home.get("team") or {}, away.get("team") or {}
        if not (home_team.get("displayName") and away_team.get("displayName")):
            continue
        status = event.get("status") or competition.get("status") or {}
        kind = status.get("type") or {}
        state = kind.get("state") if kind.get("state") in ("pre", "in", "post") else "pre"
        home_odds, away_odds, book = _moneyline(competition)
        rows.append({
            "espn_id": str(event["id"]), "sport_key": sport_key, "league": SPORTS[sport_key][1],
            "home_team": home_team["displayName"], "away_team": away_team["displayName"],
            "home_team_id": str(home_team.get("id") or ""), "away_team_id": str(away_team.get("id") or ""),
            "commence_time": start, "state": state, "status_detail": kind.get("shortDetail"),
            "completed": 1 if kind.get("completed") else 0,
            # Before tip-off ESPN reports "0", which isn't a real score.
            "home_score": _int(home.get("score")) if state != "pre" else None,
            "away_score": _int(away.get("score")) if state != "pre" else None,
            "home_odds": home_odds, "away_odds": away_odds, "bookmaker": book,
        })
    return rows


# ---------- Saving ----------

def save_games(conn, rows: list[dict]) -> int:
    stamp = db.now()
    for r in rows:
        r = {**r, "stamp": stamp}
        saved = conn.execute("SELECT id FROM games WHERE espn_id = ?", (r["espn_id"],)).fetchone()
        # The Odds API may already have saved this same game under its own id.
        game_id = saved["id"] if saved else db.find_game(
            conn, r["sport_key"], r["home_team"], r["away_team"], r["commence_time"])
        if game_id is None:
            game_id = f"espn-{r['espn_id']}"
            conn.execute(
                "INSERT INTO games (id, sport_key, league, home_team, away_team, commence_time)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (game_id, r["sport_key"], r["league"], r["home_team"], r["away_team"], r["commence_time"]),
            )
        r["id"] = game_id
        conn.execute(
            "UPDATE games SET espn_id = :espn_id, home_team_id = :home_team_id, away_team_id = :away_team_id,"
            " commence_time = :commence_time, state = :state, status_detail = :status_detail,"
            " completed = :completed, home_score = :home_score, away_score = :away_score,"
            " scores_updated_at = :stamp WHERE id = :id", r,
        )
        # Odds freeze at the start of the game, when betting closes.
        if r["state"] == "pre" and r["home_odds"] is not None:
            conn.execute(
                "UPDATE games SET home_odds = :home_odds, away_odds = :away_odds, bookmaker = :bookmaker,"
                " odds_updated_at = :stamp WHERE id = :id", r,
            )
    return len(rows)


# ---------- Deciding when to call ----------

def _paths(sport_key: str) -> list[str]:
    base = f"{SPORTS[sport_key][0]}/scoreboard"
    if sport_key != "basketball_nba":
        return [base]  # the NFL scoreboard already covers the whole week
    today = datetime.now(ZoneInfo("America/New_York"))
    days = [today, today + timedelta(days=1)]
    if today.hour < 6:  # West Coast games run past midnight Eastern
        days.insert(0, today - timedelta(days=1))
    return [f"{base}?dates={d:%Y%m%d}" for d in days]


def _wait_seconds(sport_key: str) -> int:
    """Refetch quickly while a saved game should be on, but not while ESPN is refusing us."""
    if _last_error.get(sport_key):
        return IDLE_SECONDS
    now = datetime.now(timezone.utc)
    with db.reading() as conn:
        on = conn.execute(
            "SELECT 1 FROM games WHERE sport_key = ? AND completed = 0 AND COALESCE(state, 'pre') != 'post'"
            " AND commence_time <= ? AND commence_time > ? LIMIT 1",
            (sport_key, now.isoformat(timespec="seconds"),
             (now - MAX_GAME_LENGTH).isoformat(timespec="seconds")),
        ).fetchone()
    return LIVE_SECONDS if on else IDLE_SECONDS


def refresh(force: bool = False) -> None:
    """Updates games when they're due. Never raises: saved games keep being served."""
    if not _refresh_lock.acquire(blocking=False):
        return
    try:
        for sport_key in SPORTS:
            last = _last_try.get(sport_key)
            if not force and last is not None and time.monotonic() - last < _wait_seconds(sport_key):
                continue
            _last_try[sport_key] = time.monotonic()
            try:
                rows = [r for path in _paths(sport_key) for r in parse_scoreboard(fetch_json(path), sport_key)]
                with db.writing() as conn:
                    save_games(conn, rows)
                _last_error[sport_key] = None
            except EspnError as err:
                _last_error[sport_key] = str(err)
    finally:
        _refresh_lock.release()


def working() -> bool:
    """True once ESPN has answered for every sport."""
    return all(sport in _last_try and not _last_error.get(sport) for sport in SPORTS)


def status() -> dict:
    return {
        sport: {"checked": sport in _last_try, "error": _last_error.get(sport)} for sport in SPORTS
    }


# ---------- Players ----------

def _cached(path: str, max_age: float) -> dict:
    hit = _cache.get(path)
    if hit and time.monotonic() - hit[0] < max_age:
        return hit[1]
    try:
        data = fetch_json(path)
    except EspnError:
        if hit:
            return hit[1]  # old data beats no data
        raise
    if len(_cache) > 200:
        _cache.clear()
    _cache[path] = (time.monotonic(), data)
    return data


def _player(athlete: dict) -> dict:
    injuries = athlete.get("injuries") or []
    return {
        "id": str(athlete.get("id")), "name": athlete.get("displayName") or "Unknown",
        "position": (athlete.get("position") or {}).get("abbreviation"),
        "jersey": athlete.get("jersey"),
        "headshot": (athlete.get("headshot") or {}).get("href"),
        "injury": (injuries[0] or {}).get("status") if injuries else None,
        "stats": None,
    }


def parse_roster(data: dict) -> list[dict]:
    """NBA rosters are a flat list; NFL rosters are grouped as [{position, items: [...]}]."""
    players = []
    for entry in data.get("athletes") or []:
        for athlete in entry["items"] if isinstance(entry.get("items"), list) else [entry]:
            if athlete.get("id"):
                players.append(_player(athlete))
    return players


# NFL box score group -> the columns worth showing.
NFL_STATS = {
    "passing": ("C/ATT", "YDS", "TD", "INT"),
    "rushing": ("CAR", "YDS", "TD"),
    "receiving": ("REC", "YDS", "TD"),
    "defensive": ("TOT", "SACKS"),
    "interceptions": ("INT",),
    "kicking": ("FG", "XP", "PTS"),
}
NFL_NAMES = {"passing": "Pass", "rushing": "Rush", "receiving": "Rec", "defensive": "Def",
             "interceptions": "Def", "kicking": "Kick"}


def parse_box_score(data: dict, sport_key: str) -> dict[str, dict[str, dict]]:
    """{team id: {player id: player with a readable stats line}}, best performers first."""
    teams: dict[str, dict[str, dict]] = {}
    for team in (data.get("boxscore") or {}).get("players") or []:
        found = teams.setdefault(str((team.get("team") or {}).get("id")), {})
        for group in team.get("statistics") or []:
            labels, name = group.get("labels") or [], group.get("name")
            if sport_key == "basketball_nba":
                wanted, prefix = ("PTS", "REB", "AST", "MIN"), ""
            elif name in NFL_STATS:
                wanted, prefix = NFL_STATS[name], f"{NFL_NAMES[name]}: "
            else:
                continue
            for entry in group.get("athletes") or []:
                athlete, values = entry.get("athlete") or {}, dict(zip(labels, entry.get("stats") or []))
                line = ", ".join(f"{values[w]} {w}" for w in wanted if w in values)
                if not athlete.get("id") or not line:
                    continue
                player = found.setdefault(str(athlete["id"]), {**_player(athlete), "_points": 0})
                player["stats"] = f"{player['stats']} · {prefix}{line}" if player["stats"] else prefix + line
                player["_points"] = max(player["_points"], _int(values.get("PTS")) or 0)
    if sport_key == "basketball_nba":
        return {t: dict(sorted(p.items(), key=lambda kv: -kv[1]["_points"])) for t, p in teams.items()}
    return teams


def players_for(game) -> list[dict]:
    """Both teams' players, away team first. Raises EspnError if nothing can be loaded."""
    path = SPORTS[game["sport_key"]][0]
    box: dict[str, dict[str, dict]] = {}
    if game["state"] in ("in", "post"):
        max_age = LIVE_SECONDS if game["state"] == "in" else ROSTER_SECONDS
        try:
            box = parse_box_score(_cached(f"{path}/summary?event={game['espn_id']}", max_age), game["sport_key"])
        except EspnError:
            pass  # rosters are still worth showing

    teams = []
    for side in ("away", "home"):
        team_id = game[f"{side}_team_id"]
        playing = box.get(team_id, {})
        try:
            roster = parse_roster(_cached(f"{path}/teams/{team_id}/roster", ROSTER_SECONDS))
        except EspnError:
            if not playing:
                raise
            roster = []
        by_id = {p["id"]: p for p in roster}
        players = [{**p, "injury": by_id.get(pid, p)["injury"]} for pid, p in playing.items()]
        players += [p for p in roster if p["id"] not in playing]
        teams.append({"side": side, "team": game[f"{side}_team"], "players": players})
    return teams
