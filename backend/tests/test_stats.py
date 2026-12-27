"""Tests for polls (routers/polls.py), last-five stats and predictions (stats.py). Nothing is downloaded."""
import json
from datetime import datetime, timezone

import pytest

import database as db
import stats
from test_settlement import add_game, when


def nba_row(game, date, team, opponent, score, opp_score, name="Star Guy", points=20, id="1", home="home", dnp="false"):
    return {"game_id": game, "season_type": "2", "game_date": date, "athlete_id": id, "athlete_display_name": name,
            "team_display_name": team, "opponent_team_display_name": opponent, "home_away": home,
            "team_score": str(score), "opponent_team_score": str(opp_score), "did_not_play": dnp,
            "minutes": "" if dnp == "true" else "30.0", "points": str(points), "rebounds": "5", "assists": "3",
            "athlete_position_abbreviation": "G"}


def season():
    """Clippers win their six games by 10; Lakers lose theirs. Star scores 10, 12, 14, 16, 18, 20."""
    rows = []
    for i in range(6):
        date = f"2026-12-{10 + i}"
        rows.append(nba_row(f"g{i}", date, "LA Clippers", "Los Angeles Lakers", 110, 100, points=10 + 2 * i))
        rows.append(nba_row(f"g{i}", date, "Los Angeles Lakers", "LA Clippers", 100, 110, home="away", id="2",
                            name="Tim Hardaway Jr.", points=8))
    rows.append(nba_row("g5", "2026-12-15", "LA Clippers", "Los Angeles Lakers", 110, 100, id="3", name="Hurt Guy",
                        dnp="true"))
    return rows


@pytest.fixture
def loaded(client, monkeypatch):
    monkeypatch.setattr(stats, "fetch_csv", lambda url: iter(season()))
    stats.load(stats.NBA)
    add_game("g1")
    with db.writing() as conn:  # the odds feed spells it differently on purpose
        conn.execute("UPDATE games SET home_team = 'Los Angeles Clippers', away_team = 'Los Angeles Lakers'")


def trend(player, line, stat="Points"):
    with db.reading() as conn:
        game = conn.execute("SELECT * FROM games WHERE id = 'g1'").fetchone()
        return stats.prop_trend(conn, game, {"player": player, "stat": stat, "line": line})


# ---------- Last five ----------

def test_last_five_and_averages(loaded):
    t = trend("Star Guy", 13.5)
    assert [g["value"] for g in t["last5"]] == [20, 18, 16, 14, 12]  # newest first
    assert (t["last5_avg"], t["season_avg"], t["last5_over"]) == (16, 15, 4)
    assert t["projection"] == 15.3 and t["lean"] == "over"
    assert trend("Star Guy", 25.5)["lean"] == "under"
    assert trend("Star Guy", 15.5)["lean"] == "even"


def test_names_match_without_jr_or_accents(loaded):
    assert trend("Tim Hardaway", 7.5)["season_avg"] == 8
    assert stats.name_key("Nikola Jokić") == stats.name_key("Nikola Jokic")
    assert stats.name_key("Shai Gilgeous-Alexander") == stats.name_key("Shai Gilgeous Alexander")


def test_unknown_or_ambiguous_players_get_no_stats(loaded):
    assert trend("Nobody Here", 10.5) is None
    with db.writing() as conn:  # two Star Guys, neither on these teams
        conn.execute("UPDATE player_games SET team_key = 'elsewhere' WHERE player_id = '1'")
        conn.execute("INSERT INTO player_games SELECT sport_key, '99', name, name_key, position, team_key, opponent,"
                     " date, points, rebounds, assists, NULL, NULL, NULL FROM player_games WHERE player_id = '1'")
    assert trend("Star Guy", 10.5) is None


def test_props_come_with_their_trend(client, h, loaded):
    prop = {"id": "p", "player": "Star Guy", "stat": "Points", "line": 13.5, "over_odds": -110, "under_odds": -110,
            "bookmaker": "DraftKings"}
    with db.writing() as conn:
        conn.execute("INSERT INTO prop_calls (game_id, fetched_at, credits, props) VALUES ('g1', ?, 3, ?)",
                     (db.now(), json.dumps([prop, {**prop, "id": "q", "player": "Nobody Here"}])))
    props = client.get("/games/g1/props", headers=h[1]).json()["props"]
    assert props[0]["trend"]["last5_avg"] == 16 and props[1]["trend"] is None


def test_player_list_without_espn(client, loaded):
    away, home = client.get("/games/g1/players").json()
    assert (away["side"], home["team"]) == ("away", "Los Angeles Clippers")
    assert [p["name"] for p in home["players"]] == ["Star Guy"]  # didn't play = not listed
    assert home["players"][0]["stats"] == "Last 5: 16.0 PTS · 5.0 REB · 3.0 AST"


# ---------- Predictions ----------

def test_better_team_is_favored(client, loaded):
    body = client.get("/games/g1/insights").json()
    p = body["prediction"]
    assert p["home"] > 60 and p["home"] + p["away"] == 100
    assert p["odds_home"] == 62  # -200 against +150, without the sportsbook's cut
    assert [t["record"] for t in body["teams"]] == ["0-6", "6-0"]
    assert body["teams"][1]["last5"][0] == {"result": "W", "score": "110-100", "home": True,
                                            "opponent": "Los Angeles Lakers", "date": "2026-12-15"}
    assert body["through"] == "2026-12-15"


def test_no_prediction_without_enough_games(client, loaded):
    with db.writing() as conn:
        conn.execute("DELETE FROM team_games WHERE date > '2026-12-12'")
    assert client.get("/games/g1/insights").json()["prediction"] is None


def test_no_stats_is_not_an_error(client):
    add_game("g1")
    assert client.get("/games/g1/insights").json() == {"teams": [], "prediction": None, "through": None}


def test_failed_download_keeps_the_old_stats(client, loaded, monkeypatch):
    def broken(url):
        raise stats.StatsError("offline")
    monkeypatch.setattr(stats, "fetch_csv", broken)
    with db.writing() as conn:
        conn.execute("UPDATE stats_loads SET loaded_at = ?", (when(-7),))
    assert stats.load_due() is False
    assert trend("Star Guy", 13.5)["games_played"] == 6


def test_nfl_loader(monkeypatch):
    games = [{"game_id": "2026_01_SF_LA", "season": "2026", "game_type": "REG", "gameday": "2026-09-13",
              "home_team": "LA", "away_team": "SF", "home_score": "24", "away_score": "20"},
             {"game_id": "future", "season": "2026", "game_type": "REG", "gameday": "2027-01-03",
              "home_team": "SF", "away_team": "LA", "home_score": "", "away_score": ""}]
    players = [{"game_id": "2026_01_SF_LA", "player_id": "a", "player_display_name": "QB One", "position": "QB",
                "team": "LA", "opponent_team": "SF", "passing_yards": "251", "rushing_yards": "-2",
                "receiving_yards": ""}]
    monkeypatch.setattr(stats, "fetch_csv", lambda url: iter(games if "games.csv" in url else players))
    rows, teams = stats._load_nfl(datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert len(teams) == 2 and teams[0][2] == db.team_key("Los Angeles Rams")
    assert rows[0][6:] == ("San Francisco 49ers", "2026-09-13", None, None, None, 251, -2, 0)


# ---------- Polls ----------

def test_vote_change_and_count(client, h):
    add_game("g1")
    assert client.post("/games/g1/vote", json={"side": "home"}, headers=h[1]).json()["home"] == 1
    client.post("/games/g1/vote", json={"side": "home"}, headers=h[2])
    changed = client.post("/games/g1/vote", json={"side": "away"}, headers=h[1]).json()
    assert changed == {"game_id": "g1", "home": 1, "away": 1, "mine": "away"}
    assert client.get("/polls", headers=h[3]).json() == [{"game_id": "g1", "home": 1, "away": 1, "mine": None}]


def test_voting_needs_login_and_closes_at_the_start(client, h):
    add_game("g1", hours=-1)
    assert client.post("/games/g1/vote", json={"side": "home"}).status_code == 401
    assert client.post("/games/g1/vote", json={"side": "home"}, headers=h[1]).status_code == 400
    assert client.post("/games/nope/vote", json={"side": "home"}, headers=h[1]).status_code == 404
