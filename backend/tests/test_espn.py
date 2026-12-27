"""Tests for live games and players (espn_feed.py) and player odds (props_for in odds_feed.py)."""
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

import database as db
import espn_feed
import odds_feed


def at(hours):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%MZ")


def event(id, away, home, hours, state="pre", scores=("0", "0"), odds=("+238", "-292"), detail="", completed=False):
    """One game shaped like ESPN's scoreboard."""
    side = lambda where, team, score: {  # noqa: E731
        "homeAway": where, "score": score, "team": {"id": team[0], "displayName": team[1]}}
    competition = {"competitors": [side("home", home, scores[1]), side("away", away, scores[0])]}
    if odds:
        competition["odds"] = [{"provider": {"name": "DraftKings"}, "moneyline": {
            "away": {"open": {"odds": "+100"}, "close": {"odds": odds[0]}},
            "home": {"open": {"odds": "-120"}, "close": {"odds": odds[1]}}}}]
    return {"id": id, "date": at(hours), "competitions": [competition],
            "status": {"period": 0, "type": {"state": state, "completed": completed, "shortDetail": detail}}}


NETS, PELS = ("17", "Brooklyn Nets"), ("3", "New Orleans Pelicans")
CLIPS, LAKERS = ("12", "LA Clippers"), ("13", "Los Angeles Lakers")
VIKES, COMMS = ("16", "Minnesota Vikings"), ("28", "Washington Commanders")

LABELS = ["MIN", "PTS", "FG", "3PT", "FT", "REB", "AST"]


class FakeEspn:
    def __init__(self):
        self.calls, self.fail = [], False
        self.nba = [
            event("1", PELS, NETS, -2, "in", ("82", "84"), odds=None, detail="9:53 - 4th"),
            event("2", LAKERS, CLIPS, 5),
        ]
        self.nfl = [event("3", COMMS, VIKES, 3, odds=("EVEN", "-120"))]

    def __call__(self, path):
        self.calls.append(path)
        if self.fail:
            raise espn_feed.EspnError("down")
        if "nba/scoreboard" in path:
            return {"events": self.nba}
        if "nfl/scoreboard" in path:
            return {"events": self.nfl}
        if path.endswith("teams/17/roster"):
            return {"athletes": [
                {"id": "10", "displayName": "Bench Guy", "jersey": "5", "position": {"abbreviation": "G"},
                 "injuries": [{"status": "Out"}]},
                {"id": "11", "displayName": "Star Guy", "headshot": {"href": "https://x/11.png"}, "injuries": []}]}
        if path.endswith("teams/16/roster"):
            return {"athletes": [{"position": "offense", "items": [{"id": "20", "displayName": "QB One"}]},
                                 {"position": "defense", "items": [{"id": "21", "displayName": "LB One"}]}]}
        if path.endswith("/roster"):
            return {"athletes": []}
        if "summary?event=1" in path:
            return {"boxscore": {"players": [{"team": {"id": "17"}, "statistics": [{"labels": LABELS, "athletes": [
                {"athlete": {"id": "12", "displayName": "Role Guy"}, "stats": ["20", "6", "3-5", "0-0", "0-0", "4", "1"]},
                {"athlete": {"id": "11", "displayName": "Star Guy"}, "stats": ["32", "24", "8-14", "2-3", "6-7", "12", "6"]},
                {"athlete": {"id": "10", "displayName": "Bench Guy"}, "didNotPlay": True, "stats": []}]}]}]}}
        raise AssertionError(path)


@pytest.fixture
def espn(monkeypatch):
    fake = FakeEspn()
    monkeypatch.setattr(espn_feed, "fetch_json", fake)
    return fake


def test_live_games_have_score_and_clock_and_are_closed_for_betting(client, espn):
    live = client.get("/games/live").json()
    assert len(live) == 1
    assert (live[0]["away_team"], live[0]["away_score"], live[0]["home_score"]) == ("New Orleans Pelicans", 82, 84)
    assert live[0]["state"] == "in" and live[0]["status_detail"] == "9:53 - 4th"
    assert "espn-1" not in [g["id"] for g in client.get("/games").json()]


def test_real_odds_without_an_api_key(client, espn):
    games = {g["id"]: g for g in client.get("/games").json()}
    assert set(games) == {"espn-2", "espn-3"}
    assert (games["espn-2"]["away_odds"], games["espn-2"]["home_odds"]) == (238, -292)
    assert games["espn-3"]["away_odds"] == 100  # "EVEN"
    assert games["espn-2"]["bookmaker"] == "DraftKings"
    assert games["espn-2"]["home_score"] is None  # not started, so not 0-0


def test_odds_freeze_when_the_game_starts(client, espn):
    client.get("/games")
    espn.nba[1] = event("2", LAKERS, CLIPS, 0, "in", ("2", "0"), odds=("+900", "-2000"))
    espn_feed.refresh(force=True)
    assert client.get("/games/espn-2").json()["home_odds"] == -292


def test_finished_and_postponed_games_leave_both_lists(client, espn):
    client.get("/games")
    espn.nba[0] = event("1", PELS, NETS, -3, "post", ("99", "101"), completed=True)
    espn.nfl[0] = event("3", COMMS, VIKES, 3, "post")  # postponed
    espn_feed.refresh(force=True)
    assert client.get("/games/live").json() == []
    assert [g["id"] for g in client.get("/games").json()] == ["espn-2"]


def test_saved_games_survive_espn_being_down(client, espn):
    client.get("/games")
    espn.fail = True
    espn_feed.refresh(force=True)
    assert len(client.get("/games").json()) == 2
    assert "down" in client.get("/games/status").json()["espn"]["basketball_nba"]["error"]


def test_opening_the_app_again_does_not_refetch(client, espn):
    client.get("/games")
    count = len(espn.calls)
    client.get("/games")
    client.get("/games/live")
    assert len(espn.calls) == count


def test_live_players_show_stats_best_first_then_the_bench(client, espn):
    client.get("/games")
    away, home = client.get("/games/espn-1/players").json()
    assert (away["side"], home["side"], home["team"]) == ("away", "home", "Brooklyn Nets")
    assert [p["name"] for p in home["players"]] == ["Star Guy", "Role Guy", "Bench Guy"]
    assert home["players"][0]["stats"] == "24 PTS, 12 REB, 6 AST, 32 MIN"
    assert home["players"][2]["stats"] is None and home["players"][2]["injury"] == "Out"


def test_nfl_rosters_are_grouped(client, espn):
    client.get("/games")
    home = client.get("/games/espn-3/players").json()[1]
    assert [p["name"] for p in home["players"]] == ["QB One", "LB One"]


def test_nfl_box_score_combines_a_players_stats():
    data = {"boxscore": {"players": [{"team": {"id": "16"}, "statistics": [
        {"name": "passing", "labels": ["C/ATT", "YDS", "AVG", "TD", "INT"],
         "athletes": [{"athlete": {"id": "20", "displayName": "QB One"}, "stats": ["22/31", "210", "6.8", "1", "0"]}]},
        {"name": "rushing", "labels": ["CAR", "YDS", "AVG", "TD", "LONG"],
         "athletes": [{"athlete": {"id": "20", "displayName": "QB One"}, "stats": ["3", "15", "5.0", "0", "9"]}]},
    ]}]}}
    player = espn_feed.parse_box_score(data, "americanfootball_nfl")["16"]["20"]
    assert player["stats"] == "Pass: 22/31 C/ATT, 210 YDS, 1 TD, 0 INT · Rush: 3 CAR, 15 YDS, 0 TD"


def test_players_unavailable_is_a_clear_error(client, espn):
    client.get("/games")
    espn.fail = True
    assert client.get("/games/espn-3/players").status_code == 503


# ---------- Both feeds together, and player odds ----------

def outcome(side, player, price, point):
    return {"name": side, "description": player, "price": price, "point": point}


class FakeOdds:
    def __init__(self):
        self.calls = []
        self.empty = False

    def __call__(self, path, params):
        self.calls.append(path)
        if "/events/" in path:
            if self.empty:
                return {"bookmakers": []}, 400
            return {"bookmakers": [{"title": "DraftKings", "markets": [{"key": "player_points", "outcomes": [
                outcome("Over", "LeBron James", -115, 22.5), outcome("Under", "LeBron James", -105, 22.5),
                outcome("Over", "One Sided", -110, 9.5)]}]}]}, 400
        if path == "/sports/basketball_nba/odds/":
            return [{"id": "odds-2", "commence_time": at(5), "home_team": "Los Angeles Clippers",
                     "away_team": "Los Angeles Lakers", "bookmakers": [{"title": "FanDuel", "markets": [
                         {"key": "h2h", "outcomes": [{"name": "Los Angeles Clippers", "price": -300},
                                                     {"name": "Los Angeles Lakers", "price": 240}]}]}]}], 400
        return [], 400


@pytest.fixture
def odds(monkeypatch):
    fake = FakeOdds()
    monkeypatch.setenv("ODDS_API_KEY", "test-key")
    monkeypatch.setattr(odds_feed, "fetch_json", fake)
    return fake


def test_same_game_from_both_feeds_is_listed_once(client, espn, odds):
    ids = [g["id"] for g in client.get("/games").json()]
    assert sorted(ids) == ["espn-2", "espn-3"]  # "LA" and "Los Angeles" Clippers matched
    assert not any("scores" in c for c in odds.calls)  # ESPN scores are free


def test_match_works_when_the_odds_api_came_first(client, espn, odds):
    espn.fail = True
    assert [g["id"] for g in client.get("/games").json()] == ["odds-2"]
    espn.fail = False
    espn_feed.refresh(force=True)
    assert sorted(g["id"] for g in client.get("/games").json()) == ["espn-3", "odds-2"]


def test_player_odds_are_real_and_only_paid_for_once(client, espn, odds, h):
    client.get("/games")
    body = client.get("/games/espn-2/props", headers=h[1]).json()
    assert body["message"] is None and len(body["props"]) == 1
    prop = body["props"][0]
    assert (prop["player"], prop["stat"], prop["line"], prop["over_odds"], prop["under_odds"]) == \
        ("LeBron James", "Points", 22.5, -115, -105)
    client.get("/games/espn-2/props", headers=h[2])
    assert sum("/events/" in c for c in odds.calls) == 1


def test_player_odds_need_login_a_key_and_an_upcoming_game(client, espn, h):
    client.get("/games")
    assert client.get("/games/espn-2/props").status_code == 401
    no_key = client.get("/games/espn-2/props", headers=h[1]).json()
    assert no_key["props"] == [] and "turned on" in no_key["message"]
    assert "closes" in client.get("/games/espn-1/props", headers=h[1]).json()["message"]


def test_daily_credit_limit(client, espn, odds, h, monkeypatch):
    monkeypatch.setenv("PROPS_DAILY_CREDITS", "2")
    client.get("/games")
    body = client.get("/games/espn-2/props", headers=h[1]).json()
    assert body["props"] == [] and "limit" in body["message"]
    assert not any("/events/" in c for c in odds.calls)


def test_empty_player_odds_cost_nothing(client, espn, odds, h):
    odds.empty = True
    client.get("/games")
    assert "yet" in client.get("/games/espn-2/props", headers=h[1]).json()["message"]
    assert client.get("/games/status").json()["player_odds_credits_today"] == 0


def test_databases_from_before_this_change_are_upgraded(db_path):
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE games (id TEXT PRIMARY KEY, sport_key TEXT NOT NULL, league TEXT NOT NULL,"
                 " home_team TEXT NOT NULL, away_team TEXT NOT NULL, commence_time TEXT NOT NULL, home_odds INTEGER,"
                 " away_odds INTEGER, bookmaker TEXT, odds_updated_at TEXT, completed INTEGER NOT NULL DEFAULT 0,"
                 " home_score INTEGER, away_score INTEGER, scores_updated_at TEXT, source TEXT NOT NULL DEFAULT 'live')")
    conn.execute("INSERT INTO games (id, sport_key, league, home_team, away_team, commence_time)"
                 " VALUES ('old-odds-id', 'basketball_nba', 'NBA', 'A', 'B', '2026-01-01T00:00:00+00:00')")
    conn.commit()
    conn.close()
    db.init_db()
    with db.reading() as c:
        assert c.execute("SELECT espn_id, state FROM games").fetchone()["espn_id"] is None


# ---------- When ESPN refuses us (it returned 403 to the live server) ----------

class LiveOdds(FakeOdds):
    """One NBA game that started an hour ago."""

    def __init__(self):
        super().__init__()
        self.scores = [{"id": "on-now", "completed": False, "home_team": "Brooklyn Nets",
                        "away_team": "New Orleans Pelicans", "scores": [
                            {"name": "Brooklyn Nets", "score": "84"}, {"name": "New Orleans Pelicans", "score": "82"}]}]

    def __call__(self, path, params):
        if path == "/sports/basketball_nba/odds/":
            self.calls.append(path)
            return [{"id": "on-now", "commence_time": at(-1), "home_team": "Brooklyn Nets",
                     "away_team": "New Orleans Pelicans", "bookmakers": [{"title": "FanDuel", "markets": [
                         {"key": "h2h", "outcomes": [{"name": "Brooklyn Nets", "price": -120},
                                                     {"name": "New Orleans Pelicans", "price": 100}]}]}]}], 400
        if path.endswith("/scores/"):
            self.calls.append(path)
            return (self.scores if "nba" in path else []), 400
        return super().__call__(path, params)


@pytest.fixture
def blocked(espn, monkeypatch):
    espn.fail = True
    fake = LiveOdds()
    monkeypatch.setenv("ODDS_API_KEY", "test-key")
    monkeypatch.setattr(odds_feed, "fetch_json", fake)
    return fake


def rewind_scores(minutes):
    """Pretends the last scores call was longer ago."""
    old = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat(timespec="seconds")
    with db.writing() as conn:
        conn.execute("UPDATE feed_runs SET fetched_at = ? WHERE kind = 'scores'", (old,))
        conn.execute("UPDATE games SET scores_updated_at = ?", (old,))


def test_live_scores_without_espn(client, blocked):
    game = client.get("/games/live").json()[0]
    assert (game["state"], game["away_score"], game["home_score"]) == ("in", 82, 84)
    assert game["scores_updated_at"] and client.get("/games").json() == []


def test_live_game_with_no_score_yet_does_not_invent_one(client, blocked):
    blocked.scores[0]["scores"] = None
    game = client.get("/games/live").json()[0]
    assert (game["state"], game["away_score"], game["home_score"]) == ("in", None, None)


def test_game_missing_from_the_live_feed_is_over(client, blocked):
    client.get("/games/live")
    blocked.scores = []
    rewind_scores(31)
    assert client.get("/games/live").json() == []


def test_live_scores_are_limited(client, blocked, monkeypatch):
    client.get("/games/live")
    client.get("/games/live")
    assert sum("scores" in c for c in blocked.calls) == 1  # not again for 30 minutes
    monkeypatch.setenv("SCORES_DAILY_CREDITS", "0")
    rewind_scores(31)
    client.get("/games/live")
    assert sum("scores" in c for c in blocked.calls) == 1


def test_player_odds_limit_shrinks_while_espn_is_down(client, blocked):
    client.get("/games")
    assert client.get("/games/status").json()["player_odds_daily_limit"] == 4


def test_we_say_who_we_are():
    assert "NSJ-Wager" in espn_feed.USER_AGENT and "Mozilla" not in espn_feed.USER_AGENT
