"""
Real player and team stats: last-five averages, player lists and predictions.

Where they come from (free, no key, both licensed CC BY 4.0, so the app credits them):
- NBA: SportsDataverse (github.com/sportsdataverse), every player's box score this season
- NFL: nflverse (github.com/nflverse), every player's weekly stats and all final scores
Both are updated about once a day, so a game shows up here the next day.

A background thread downloads them every 6 hours into player_games and team_games.
If a download fails, the stats already saved keep being used.

Predictions
-----------
Games:   each team gets a rating = average scoring margin, adjusted for its opponents.
         Rating gap + home advantage -> chance of winning. Tested on finished games using
         only earlier results: right 62% of the time (NBA, 2026-27) and 63% (NFL, 2023-26).
Players: 70% season average + 30% last-five average, compared with the sportsbook's line.
         This has NOT been tested against real past lines, so the app says "stats lean",
         and never a percentage.
"""
import csv
import io
import logging
import math
import statistics
import threading
import unicodedata
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import database as db

log = logging.getLogger("nsj.stats")
NBA, NFL = "basketball_nba", "americanfootball_nfl"
RELOAD_EVERY = timedelta(hours=6)
RETRY_SECONDS = 30 * 60
NBA_URL = ("https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
           "espn_nba_player_boxscores/player_box_{season}.csv")
NFL_PLAYERS_URL = ("https://github.com/nflverse/nflverse-data/releases/download/"
                   "stats_player/stats_player_week_{season}.csv")
NFL_GAMES_URL = "https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv"

# What a player pick can be about -> its column in player_games, and a short label.
STATS = {
    "Points": ("points", "PTS"), "Rebounds": ("rebounds", "REB"), "Assists": ("assists", "AST"),
    "Passing Yards": ("passing_yards", "pass yds"), "Rushing Yards": ("rushing_yards", "rush yds"),
    "Receiving Yards": ("receiving_yards", "rec yds"),
}
SPORT_STATS = {NBA: ("Points", "Rebounds", "Assists"), NFL: ("Passing Yards", "Rushing Yards", "Receiving Yards")}

NFL_TEAMS = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens", "BUF": "Buffalo Bills",
    "CAR": "Carolina Panthers", "CHI": "Chicago Bears", "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns",
    "DAL": "Dallas Cowboys", "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars", "KC": "Kansas City Chiefs",
    "LA": "Los Angeles Rams", "LAC": "Los Angeles Chargers", "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins",
    "MIN": "Minnesota Vikings", "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
    "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers", "SEA": "Seattle Seahawks",
    "SF": "San Francisco 49ers", "TB": "Tampa Bay Buccaneers", "TEN": "Tennessee Titans",
    "WAS": "Washington Commanders",
}


class StatsError(Exception):
    """A dataset couldn't be downloaded or didn't look right."""


# ---------- Downloading ----------

def fetch_csv(url: str):
    """Rows of a CSV as dicts. Tests replace this."""
    request = urllib.request.Request(url, headers={"User-Agent": "NSJ-Wager/1.0 (student project)"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            yield from csv.DictReader(io.TextIOWrapper(response, encoding="utf-8", newline=""))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, csv.Error) as err:
        raise StatsError(f"{url.rsplit('/', 1)[1]}: {err}") from err


def name_key(name: str) -> str:
    """'Tim Hardaway Jr.' and 'Tim Hardaway' match; so do accented and plain spellings."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    words = "".join(c if c.isalnum() or c == " " else "" for c in plain.replace("-", " ")).split()
    while len(words) > 2 and words[-1] in ("jr", "sr", "ii", "iii", "iv", "v"):
        words.pop()
    return "".join(words)


def _num(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _load_nba(now: datetime) -> tuple[list, list]:
    season = now.year + 1 if now.month >= 10 else now.year  # named for the year it ends
    players, teams = [], {}
    for r in fetch_csv(NBA_URL.format(season=season)):
        if r["season_type"] == "1" or not r["team_score"]:  # preseason
            continue
        team, opponent = r["team_display_name"], r["opponent_team_display_name"]
        teams[(r["game_id"], team)] = (NBA, r["game_date"], db.team_key(team), opponent, r["home_away"] == "home",
                                       int(_num(r["team_score"])), int(_num(r["opponent_team_score"])))
        if r["did_not_play"].lower() == "true" or not r["minutes"]:
            continue
        players.append((NBA, r["athlete_id"], r["athlete_display_name"], name_key(r["athlete_display_name"]),
                        r["athlete_position_abbreviation"], db.team_key(team), opponent, r["game_date"],
                        _num(r["points"]), _num(r["rebounds"]), _num(r["assists"]), None, None, None))
    return players, list(teams.values())


def _load_nfl(now: datetime) -> tuple[list, list]:
    season = now.year if now.month >= 8 else now.year - 1
    dates, teams = {}, []
    for g in fetch_csv(NFL_GAMES_URL):
        if g["season"] != str(season) or g["game_type"] == "PRE" or not g["home_score"]:
            continue
        dates[g["game_id"]] = g["gameday"]
        home, away = NFL_TEAMS[g["home_team"]], NFL_TEAMS[g["away_team"]]
        hs, as_ = int(_num(g["home_score"])), int(_num(g["away_score"]))
        teams.append((NFL, g["gameday"], db.team_key(home), away, True, hs, as_))
        teams.append((NFL, g["gameday"], db.team_key(away), home, False, as_, hs))
    players = []
    for r in fetch_csv(NFL_PLAYERS_URL.format(season=season)):
        if r["game_id"] not in dates:
            continue
        players.append((NFL, r["player_id"], r["player_display_name"], name_key(r["player_display_name"]),
                        r["position"], db.team_key(NFL_TEAMS[r["team"]]), NFL_TEAMS[r["opponent_team"]],
                        dates[r["game_id"]], None, None, None,
                        _num(r["passing_yards"]), _num(r["rushing_yards"]), _num(r["receiving_yards"])))
    return players, teams


LOADERS = {NBA: _load_nba, NFL: _load_nfl}


def load(sport_key: str) -> None:
    """Downloads one sport and swaps it in, all or nothing."""
    try:
        players, teams = LOADERS[sport_key](datetime.now(timezone.utc))
    except KeyError as err:
        raise StatsError(f"unexpected data: {err}") from err
    if not players or not teams:
        raise StatsError("no games yet this season")
    with db.writing() as conn:
        for table in ("player_games", "team_games"):
            conn.execute(f"DELETE FROM {table} WHERE sport_key = ?", (sport_key,))
        conn.executemany(f"INSERT INTO player_games VALUES ({', '.join('?' * 14)})", players)
        conn.executemany("INSERT INTO team_games VALUES (?, ?, ?, ?, ?, ?, ?)", teams)
        conn.execute("INSERT OR REPLACE INTO stats_loads VALUES (?, ?, ?)",
                     (sport_key, db.now(), max(t[1] for t in teams)))


def load_due() -> bool:
    """Loads whichever sports are old. Returns False if any failed."""
    ok = True
    for sport_key in LOADERS:
        with db.reading() as conn:
            row = conn.execute("SELECT loaded_at FROM stats_loads WHERE sport_key = ?", (sport_key,)).fetchone()
        if row and datetime.now(timezone.utc) - datetime.fromisoformat(row["loaded_at"]) < RELOAD_EVERY:
            continue
        try:
            load(sport_key)
        except StatsError as err:
            log.warning("Stats not updated for %s: %s", sport_key, err)
            ok = False
    return ok


def start() -> threading.Event:
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            try:
                ok = load_due()
            except Exception:
                log.exception("Loading stats failed; will try again")
                ok = False
            stop.wait(RELOAD_EVERY.total_seconds() / 6 if ok else RETRY_SECONDS)

    threading.Thread(target=loop, name="stats", daemon=True).start()
    return stop


def status() -> dict:
    with db.reading() as conn:
        return {r["sport_key"]: {"loaded_at": r["loaded_at"], "games_through": r["through"]}
                for r in conn.execute("SELECT * FROM stats_loads")}


# ---------- Players ----------

def _find_player(conn, game, name: str) -> str | None:
    """The player's id. Two players can share a name, so prefer one on these teams."""
    rows = conn.execute(
        "SELECT player_id, team_key, MAX(date) FROM player_games WHERE sport_key = ? AND name_key = ?"
        " GROUP BY player_id", (game["sport_key"], name_key(name))).fetchall()
    teams = {db.team_key(game["home_team"]), db.team_key(game["away_team"])}
    here = [r["player_id"] for r in rows if r["team_key"] in teams]
    if len(here) == 1:
        return here[0]
    return rows[0]["player_id"] if len(rows) == 1 else None  # just traded, or no safe match


def _games(conn, sport_key: str, player_id: str) -> list:
    return conn.execute("SELECT * FROM player_games WHERE sport_key = ? AND player_id = ? ORDER BY date DESC",
                        (sport_key, player_id)).fetchall()


def prop_trend(conn, game, prop: dict) -> dict | None:
    """Last five games, averages, and which way the stats lean on this line."""
    player_id = _find_player(conn, game, prop["player"])
    if not player_id:
        return None
    column = STATS[prop["stat"]][0]
    games = _games(conn, game["sport_key"], player_id)
    values = [g[column] for g in games]
    season, last5 = statistics.fmean(values), statistics.fmean(values[:5])
    lean = projection = None
    if len(values) >= 5:
        projection = 0.7 * season + 0.3 * last5
        # How far from the line, compared with how much this player usually varies.
        spread = max(statistics.stdev(values), 0.25 * season, 1)
        gap = (projection - prop["line"]) / spread
        lean = "over" if gap >= 0.2 else "under" if gap <= -0.2 else "even"
    return {
        "last5": [{"date": g["date"], "opponent": g["opponent"], "value": g[column]} for g in games[:5]],
        "last5_avg": round(last5, 1), "season_avg": round(season, 1), "games_played": len(values),
        "last5_over": sum(v > prop["line"] for v in values[:5]),
        "projection": None if projection is None else round(projection, 1), "lean": lean,
    }


def team_players(conn, game) -> list[dict]:
    """Everyone who has played for each team lately, with last-five averages. Away team first."""
    teams = []
    for side in ("away", "home"):
        key = db.team_key(game[f"{side}_team"])
        recent = [r["date"] for r in conn.execute(
            "SELECT date FROM team_games WHERE sport_key = ? AND team_key = ? ORDER BY date DESC LIMIT 5",
            (game["sport_key"], key))]
        if not recent:
            continue
        rows = conn.execute(
            "SELECT * FROM player_games p WHERE sport_key = ? AND player_id IN (SELECT player_id FROM player_games"
            " WHERE sport_key = ? AND team_key = ? AND date >= ?) ORDER BY date DESC",
            (game["sport_key"], game["sport_key"], key, recent[-1])).fetchall()
        by_player = defaultdict(list)
        for r in rows:
            by_player[r["player_id"]].append(r)
        players = []
        for player_id, games in by_player.items():
            if games[0]["team_key"] != key:
                continue  # traded away
            averages = {s: statistics.fmean(g[STATS[s][0]] for g in games[:5]) for s in SPORT_STATS[game["sport_key"]]}
            if game["sport_key"] == NFL:
                averages = {s: a for s, a in averages.items() if a >= 1}  # a guard has no passing yards
                if not averages:
                    continue
            count = min(5, len(games))
            players.append({
                "id": player_id, "name": games[0]["name"], "position": games[0]["position"] or None,
                "stats": f"Last {count}: " + " · ".join(f"{a:.1f} {STATS[s][1]}" for s, a in averages.items()),
                "_rank": max(averages.values()) if game["sport_key"] == NFL else averages["Points"],
            })
        players.sort(key=lambda p: -p["_rank"])
        teams.append({"side": side, "team": game[f"{side}_team"], "players": players})
    return teams


# ---------- Games ----------

# (home advantage in points, how strongly to pull ratings to average, spread of results)
MODEL = {NBA: (2.5, 10, 15), NFL: (1.8, 6, 15)}
MIN_GAMES = 5


def _ratings(conn, sport_key: str) -> dict[str, float]:
    home_edge, pull, _ = MODEL[sport_key]
    results = defaultdict(list)
    for g in conn.execute("SELECT * FROM team_games WHERE sport_key = ?", (sport_key,)):
        edge = home_edge if g["home"] else -home_edge
        results[g["team_key"]].append((db.team_key(g["opponent"]), g["points_for"] - g["points_against"] - edge))
    ratings = dict.fromkeys(results, 0.0)
    for _ in range(15):  # repeat so beating good teams counts for more
        ratings = {t: sum(margin + ratings.get(opponent, 0) for opponent, margin in games) / (len(games) + pull)
                   for t, games in results.items()}
    return ratings


def _form(conn, game, side: str) -> dict | None:
    games = conn.execute("SELECT * FROM team_games WHERE sport_key = ? AND team_key = ? ORDER BY date DESC",
                         (game["sport_key"], db.team_key(game[f"{side}_team"]))).fetchall()
    if not games:
        return None

    def result(g):
        return "W" if g["points_for"] > g["points_against"] else "L" if g["points_for"] < g["points_against"] else "T"

    record = [result(g) for g in games]
    ties = record.count("T")
    return {
        "side": side, "team": game[f"{side}_team"],
        "record": f"{record.count('W')}-{record.count('L')}" + (f"-{ties}" if ties else ""),
        "last5": [{"result": result(g), "score": f"{g['points_for']}-{g['points_against']}", "home": bool(g["home"]),
                   "opponent": g["opponent"], "date": g["date"]} for g in games[:5]],
        "last5_scored": round(statistics.fmean(g["points_for"] for g in games[:5]), 1),
        "last5_allowed": round(statistics.fmean(g["points_against"] for g in games[:5]), 1),
        "_played": len(games),
    }


def _implied(american: int) -> float:
    return 100 / (american + 100) if american > 0 else -american / (-american + 100)


def insights(conn, game) -> dict:
    """Recent form for both teams, our estimate, and what the odds say."""
    forms = [f for f in (_form(conn, game, side) for side in ("away", "home")) if f] if game["sport_key"] in MODEL else []
    prediction = None
    if len(forms) == 2 and min(f["_played"] for f in forms) >= MIN_GAMES:
        ratings = _ratings(conn, game["sport_key"])
        home_edge, _, spread = MODEL[game["sport_key"]]
        margin = ratings[db.team_key(game["home_team"])] - ratings[db.team_key(game["away_team"])] + home_edge
        home = round(100 * 0.5 * (1 + math.erf(margin / spread / math.sqrt(2))))
        prediction = {"home": home, "away": 100 - home, "margin": round(abs(margin), 1), "odds_home": None}
        if game["home_odds"] and game["away_odds"]:
            h, a = _implied(game["home_odds"]), _implied(game["away_odds"])
            prediction["odds_home"] = round(100 * h / (h + a))  # without the sportsbook's cut
    through = conn.execute("SELECT through FROM stats_loads WHERE sport_key = ?", (game["sport_key"],)).fetchone()
    return {"teams": forms, "prediction": prediction, "through": through["through"] if through else None}
