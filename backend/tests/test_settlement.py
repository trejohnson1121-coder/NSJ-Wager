"""Tests for checked picks and automatic settling (settlement.py)."""
import json
from datetime import datetime, timedelta, timezone

import pytest

import database as db
import odds_feed
import settlement
from test_ledger import balance, ledger


def when(hours):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat(timespec="seconds")


def add_game(id, home_odds=-200, away_odds=150, sport="basketball_nba", hours=3):
    with db.writing() as conn:
        conn.execute(
            "INSERT INTO games (id, sport_key, league, home_team, away_team, commence_time, home_odds, away_odds,"
            " odds_event_id) VALUES (?, ?, 'NBA', ?, ?, ?, ?, ?, ?)",
            (id, sport, f"Home {id}", f"Away {id}", when(hours), home_odds, away_odds, id))


def started(id, hours=1):
    with db.writing() as conn:
        conn.execute("UPDATE games SET commence_time = ?, state = 'in' WHERE id = ?", (when(-hours), id))


def final(id, home, away):
    with db.writing() as conn:
        conn.execute("UPDATE games SET commence_time = ?, state = 'post', completed = 1, home_score = ?,"
                     " away_score = ? WHERE id = ?", (when(-3), home, away, id))


def pick(id, side="away", **extra):
    return {"game_id": id, "side": side, **extra}


def bet(client, h, picks, odds, amount=10):
    return client.post("/bets", headers=h[2], json={
        "user_id": 2, "game": "made up", "sport": "made up", "pick": "made up",
        "amount": amount, "odds": odds, "picks": picks})


def bet_status(bet_id, table="bets"):
    with db.reading() as conn:
        return settlement.shown_status(conn.execute(f"SELECT * FROM {table} WHERE id = ?", (bet_id,)).fetchone())


def status(client, r):
    return bet_status(r.json()["id"])


@pytest.fixture
def games(client):
    add_game("g1")
    add_game("g2")


# Shamar (user 2) starts with $90.

def test_win_pays_once(client, h, games):
    r = bet(client, h, [pick("g1")], 2.5)
    assert r.status_code == 201
    assert settlement.settle_finished() == 0 and status(client, r) == "pending"
    final("g1", 100, 110)
    assert settlement.settle_finished() == 1
    assert settlement.settle_finished() == 0
    assert status(client, r) == "won" and balance(client, 2) == 105  # 90 - 10 + 25


def test_loss_pays_nothing(client, h, games):
    r = bet(client, h, [pick("g1", "home")], 1.5)
    final("g1", 100, 110)
    settlement.settle_finished()
    assert status(client, r) == "lost" and balance(client, 2) == 80


def test_tie_returns_the_stake(client, h, games):
    r = bet(client, h, [pick("g1")], 2.5)
    final("g1", 13, 13)
    settlement.settle_finished()
    assert status(client, r) == "push" and balance(client, 2) == 90
    assert "Refund" in ledger(client, 2)[0]["note"]


def test_parlay_waits_for_every_game(client, h, games):
    r = bet(client, h, [pick("g1"), pick("g2")], 6.25)
    final("g1", 1, 2)
    settlement.settle_finished()
    assert status(client, r) == "pending"
    final("g2", 1, 2)
    settlement.settle_finished()
    assert status(client, r) == "won" and balance(client, 2) == 142.5  # 80 + 62.50


def test_parlay_loses_as_soon_as_one_leg_does(client, h, games):
    r = bet(client, h, [pick("g1"), pick("g2")], 6.25)
    final("g1", 2, 1)
    settlement.settle_finished()
    assert status(client, r) == "lost"
    final("g2", 1, 2)
    assert settlement.settle_finished() == 0 and balance(client, 2) == 80


def test_tied_leg_drops_out_of_a_parlay(client, h, games):
    r = bet(client, h, [pick("g1"), pick("g2")], 6.25)
    final("g1", 7, 7)
    final("g2", 1, 2)
    settlement.settle_finished()
    assert status(client, r) == "won" and balance(client, 2) == 105  # pays 2.5, not 6.25


def test_admin_settling_first_is_not_paid_again(client, h, games):
    r = bet(client, h, [pick("g1")], 2.5)
    client.post(f"/bets/{r.json()['id']}/settle", json={"status": "won"})
    final("g1", 1, 2)
    assert settlement.settle_finished() == 0 and balance(client, 2) == 105


def test_server_uses_its_own_odds_and_names(client, h, games):
    assert bet(client, h, [pick("g1")], 1000).status_code == 409  # made-up odds
    assert balance(client, 2) == 90
    saved = bet(client, h, [pick("g1")], 2.5).json()
    assert (saved["pick"], saved["game"], saved["sport"]) == ("Away g1", "Away g1 vs. Home g1", "NBA")


def test_no_bets_on_started_or_repeated_games(client, h, games):
    assert bet(client, h, [pick("g1"), pick("g1", "home")], 3.75).status_code == 400
    started("g1")
    r = bet(client, h, [pick("g1")], 2.5)
    assert r.status_code == 400 and "started" in r.json()["detail"]
    assert bet(client, h, [pick("nope")], 2.5).status_code == 404


def test_player_pick_uses_the_saved_line_and_waits_for_an_admin(client, h, games):
    prop = {"id": "player_points-Star", "player": "Star", "stat": "Points", "line": 20.5,
            "over_odds": 100, "under_odds": -120, "bookmaker": "DraftKings"}
    with db.writing() as conn:
        conn.execute("INSERT INTO prop_calls (game_id, fetched_at, credits, props) VALUES ('g1', ?, 3, ?)",
                     (db.now(), json.dumps([prop])))
    star = pick("g1", "over", market="prop", prop_id=prop["id"])
    r = bet(client, h, [star], 2.0)
    assert r.json()["pick"] == "Star Over 20.5 Points"
    parlay = bet(client, h, [star, pick("g1", "home")], 3.0)
    final("g1", 1, 2)
    settlement.settle_finished()
    assert status(client, r) == "pending"      # no player stats to grade it with
    assert status(client, parlay) == "lost"    # the team leg already lost


def test_group_bet_pays_every_member_and_closes_at_the_start(client, h, games):
    g = client.post("/group-bets", headers=h[2], json={
        "name": "Crew", "creator_id": 2, "game": "x", "sport": "x", "pick": "x", "odds": 2.5, "buy_in": 10,
        "picks": [pick("g1")]}).json()
    assert g["pick"] == "Away g1"
    client.post(f"/group-bets/{g['id']}/join", json={"user_id": 3}, headers=h[3])
    started("g1")
    late = client.post(f"/group-bets/{g['id']}/join", json={"user_id": 1}, headers=h[1])
    assert late.status_code == 400 and "started" in late.json()["detail"]
    final("g1", 1, 2)
    settlement.settle_finished()
    assert bet_status(g["id"], "group_bets") == "won"
    assert balance(client, 2) == balance(client, 3) == 105


def test_old_bets_without_picks_stay_pending(client, h, games):
    r = bet(client, h, [], 2.5)
    final("g1", 1, 2)
    assert settlement.settle_finished() == 0 and status(client, r) == "pending"


# ---------- Getting final scores ----------

@pytest.fixture
def finals(monkeypatch):
    calls = []

    def fake(path, params):
        calls.append((path, params))
        return [{"id": "g1", "completed": True, "home_team": "Home g1", "away_team": "Away g1",
                 "scores": [{"name": "Home g1", "score": "99"}, {"name": "Away g1", "score": "101"}]}], 400

    monkeypatch.setenv("ODDS_API_KEY", "test-key")
    monkeypatch.setattr(odds_feed, "fetch_json", fake)
    return calls


def test_check_once_fetches_the_final_and_pays(client, h, games, finals):
    r = bet(client, h, [pick("g1")], 2.5)
    assert settlement.check_once() == 0 and finals == []   # not started
    started("g1", hours=1)
    assert settlement.check_once() == 0 and finals == []   # too early to be over
    started("g1", hours=3)
    assert settlement.check_once() == 1
    assert finals == [("/sports/basketball_nba/scores/", {"daysFrom": 3})]
    assert status(client, r) == "won"
    settlement.check_once()
    assert len(finals) == 1                                # nothing left to wait for


def test_finals_cost_nothing_when_nobody_bet(client, games, finals):
    started("g1", hours=3)
    settlement.check_once()
    assert finals == []


def test_finals_respect_the_daily_limit(client, h, games, finals, monkeypatch):
    monkeypatch.setenv("SCORES_DAILY_CREDITS", "1")
    bet(client, h, [pick("g1")], 2.5)
    started("g1", hours=3)
    settlement.check_once()
    assert finals == []


def test_live_scores_leave_credits_for_finals(client, h, games, finals, monkeypatch):
    monkeypatch.setenv("SCORES_DAILY_CREDITS", "3")
    bet(client, h, [pick("g1")], 2.5)
    started("g1", hours=1)
    with db.writing() as conn:
        odds_feed._log(conn, "basketball_nba", "scores", True)
        conn.execute("UPDATE feed_runs SET fetched_at = ?", (
            max(when(-1), odds_feed._midnight()),))
    with db.reading() as conn:
        assert not odds_feed._is_due(conn, "basketball_nba", "scores", False)


def test_rescheduled_game_follows_the_new_time(client, games):
    new = when(48)
    with db.writing() as conn:
        odds_feed.save_odds(conn, [{"id": "g1", "sport_key": "basketball_nba", "league": "NBA", "home_team": "Home g1",
                                    "away_team": "Away g1", "commence_time": new, "home_odds": -200,
                                    "away_odds": 150, "bookmaker": "DraftKings"}])
    assert client.get("/games/g1").json()["commence_time"] == new


# ---------- Refunding bets on the old made-up games ----------

OLD, NEW = "2026-12-01T00:00:00+00:00", "2026-12-28T00:00:00+00:00"


def old_bet(game, created=OLD, stake=3000):
    """A $30 bet for Shamar saved the old way, with no legs."""
    with db.writing() as conn:
        bet_id = conn.execute(
            "INSERT INTO bets (user_id, game, sport, pick, amount_cents, odds, created_at)"
            " VALUES (2, ?, 'NBA', 'x', ?, 1.7, ?)", (game, stake, created)).lastrowid
        db.record(conn, 2, "bet_stake", -stake, bet_id=bet_id)
    return bet_id


def test_made_up_games_are_refunded_once(client):
    fake = old_bet("Boston Celtics vs. Los Angeles Lakers")
    parlay = old_bet("Miami Heat vs. Golden State Warriors | LeBron James Points")
    assert balance(client, 2) == 30
    assert settlement.refund_sample_bets() == 2 and settlement.refund_sample_bets() == 0
    assert balance(client, 2) == 90
    assert {bet_status(i) for i in (fake, parlay)} == {"push"}
    assert ledger(client, 2)[0]["note"].startswith("Refund (sample game)")


def test_real_bets_are_never_refunded(client, h, games):
    same_teams = old_bet("Boston Celtics vs. Los Angeles Lakers", created=NEW)
    other = old_bet("Brooklyn Nets vs. New York Knicks", stake=1000)
    assert settlement.refund_sample_bets() == 0
    assert {bet_status(i) for i in (same_teams, other)} == {"pending"}


def test_already_settled_bets_are_left_alone(client):
    done = old_bet("Boston Celtics vs. Los Angeles Lakers")
    client.post(f"/bets/{done}/settle", json={"status": "lost"})
    assert settlement.refund_sample_bets() == 0 and balance(client, 2) == 60


def test_made_up_group_bets_refund_every_member(client):
    with db.writing() as conn:
        conn.execute("UPDATE group_bets SET created_at = ?", (OLD,))
    assert settlement.refund_sample_bets() == 1
    assert bet_status(1, "group_bets") == "push"
    assert (balance(client, 2), balance(client, 3)) == (100, 100)


def test_refund_runs_when_the_server_starts(db_path):
    from fastapi.testclient import TestClient
    from main import app

    with TestClient(app):
        old_bet("Boston Celtics vs. Los Angeles Lakers")
    with TestClient(app) as c:
        assert balance(c, 2) == 100
