"""
Tests for real games and odds (odds_feed.py and GET /games).
They use saved sample responses in tests/fixtures/, never the real API, so they cost no credits.
"""
import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

import odds_feed

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def load(name):
    """Loads a saved response, turning {now+24h} placeholders into real UTC times."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    text = open(os.path.join(FIXTURES, name)).read()
    text = re.sub(
        r"\{now([+-]\d+)h\}",
        lambda m: (now + timedelta(hours=int(m.group(1)))).strftime("%Y-%m-%dT%H:%M:%SZ"),
        text,
    )
    return json.loads(text)


class FakeFeed:
    """Stands in for The Odds API: answers from the saved responses and counts calls."""

    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail
        self.odds = load("odds_responses.json")
        self.scores = load("scores_responses.json")

    def __call__(self, path, params):
        self.calls.append(path)
        if self.fail:
            raise odds_feed.FeedError("HTTP 401 Invalid API key")
        sport = path.split("/")[2]
        source = self.odds if path.endswith("/odds/") else self.scores
        return source.get(sport, []), 480


@pytest.fixture
def feed(monkeypatch):
    """Turns the feed on with a fake key and the fake API."""
    fake = FakeFeed()
    monkeypatch.setenv("ODDS_API_KEY", "test-key")
    monkeypatch.setattr(odds_feed, "fetch_json", fake)
    return fake


def ids(games):
    return [g["id"] for g in games]


# ---------- No API key: sample games ----------

def test_without_a_key_the_app_gets_sample_games(client):
    games = client.get("/games").json()
    assert len(games) == 6
    assert {g["source"] for g in games} == {"sample"}
    assert games[0]["home_odds"] is not None and isinstance(games[0]["home_odds"], int)
    assert games == sorted(games, key=lambda g: (g["commence_time"], g["id"]))  # soonest first
    assert client.get("/games/status").json()["enabled"] is False
    assert client.post("/games/refresh").json()["enabled"] is False  # nothing is called


def test_league_filter(client):
    nfl = client.get("/games?league=NFL").json()
    assert len(nfl) == 2 and {g["league"] for g in nfl} == {"NFL"}


# ---------- With a key: real games ----------

def test_real_games_replace_the_samples(client, feed):
    games = client.get("/games").json()
    assert {g["source"] for g in games} == {"live"}
    # soonest first; the game that already started isn't offered for betting
    assert ids(games) == ["nba-upcoming-1", "nfl-upcoming-1"]
    # NBA odds, NBA scores (a saved game has started), NFL odds; NFL has no started games
    assert feed.calls == ["/sports/basketball_nba/odds/", "/sports/basketball_nba/scores/",
                          "/sports/americanfootball_nfl/odds/"]


def test_odds_come_from_the_first_book_that_prices_both_teams(client, feed):
    client.get("/games")
    game = client.get("/games/nba-upcoming-1").json()
    assert game["away_team"] == "Boston Celtics" and game["home_team"] == "Los Angeles Lakers"
    assert (game["away_odds"], game["home_odds"]) == (-140, 120)
    assert game["bookmaker"] == "DraftKings"  # "Partial Book" only priced one team
    assert game["commence_time"].endswith("+00:00")


def test_games_without_odds_are_skipped(client, feed):
    client.get("/games")
    assert client.get("/games/nba-no-odds-3").status_code == 404


def test_saved_data_is_reused_until_it_is_old(client, feed):
    client.get("/games")
    first = len(feed.calls)
    client.get("/games")
    client.get("/games?league=NBA")
    assert len(feed.calls) == first  # opening the app again costs nothing
    client.post("/games/refresh")    # forced refresh calls again
    assert len(feed.calls) > first


def test_refresh_happens_again_once_data_is_old(client, feed, monkeypatch):
    client.get("/games")
    first = len(feed.calls)
    monkeypatch.setenv("ODDS_REFRESH_HOURS", "0")
    client.get("/games")
    assert len(feed.calls) > first


def test_scores_mark_games_final(client, feed):
    client.get("/games")  # saves odds, then fetches scores because a saved game has started
    final = client.get("/games/nba-started-2").json()
    assert final["completed"] is True
    assert (final["home_score"], final["away_score"]) == (112, 118)
    assert "nba-started-2" in ids(client.get("/games?include_started=true").json())


def test_betting_closes_when_a_game_starts(client, feed, monkeypatch):
    # Pretend the scores call hasn't happened yet: the game has started but isn't final.
    monkeypatch.setattr(feed, "scores", {})
    client.get("/games")
    started = client.get("/games/nba-started-2").json()
    assert started["completed"] is False
    assert "nba-started-2" not in ids(client.get("/games").json())


def test_scores_for_unknown_games_are_ignored(client, feed, db_path):
    client.get("/games")
    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM games WHERE id = 'never-saved'").fetchone()[0] == 0
    conn.close()


def test_no_scores_call_when_nothing_has_started(client, feed, monkeypatch):
    monkeypatch.setenv("ODDS_SPORTS", "americanfootball_nfl")
    client.get("/games")
    assert feed.calls == ["/sports/americanfootball_nfl/odds/"]  # saves 2 credits per refresh


def test_soccer_draw_price_is_ignored(client, feed, monkeypatch):
    monkeypatch.setenv("ODDS_SPORTS", "soccer_epl")
    game = client.get("/games").json()[0]
    assert game["league"] == "Soccer"
    assert (game["away_team"], game["away_odds"], game["home_odds"]) == ("Arsenal", 275, -110)


def test_feed_failure_keeps_serving_saved_games(client, monkeypatch):
    fake = FakeFeed(fail=True)
    monkeypatch.setenv("ODDS_API_KEY", "bad-key")
    monkeypatch.setattr(odds_feed, "fetch_json", fake)
    games = client.get("/games").json()
    assert len(games) == 6 and {g["source"] for g in games} == {"sample"}  # app still works
    calls = len(fake.calls)
    client.get("/games")
    assert len(fake.calls) == calls  # waits 10 minutes before retrying a failed call
    last = client.get("/games/status").json()["recent_calls"][0]
    assert last["ok"] == 0 and "401" in last["error"]


def test_status_reports_credits_left(client, feed):
    client.get("/games")
    status = client.get("/games/status").json()
    assert status["enabled"] is True
    assert status["games"] == {"live": 3}
    assert status["recent_calls"][0]["credits_remaining"] == 480


def test_bets_still_work_with_real_games(client, feed, h):
    game = client.get("/games").json()[0]
    r = client.post("/bets", json={"user_id": 2, "game": f"{game['away_team']} vs. {game['home_team']}",
                                   "sport": game["league"], "pick": game["away_team"],
                                   "amount": 10, "odds": 1.7143}, headers=h[2])
    assert r.status_code == 201
