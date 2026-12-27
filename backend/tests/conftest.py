import os
import sys

import pytest

# Tests must never use a real API key from backend/.env, so they never spend
# Odds API credits. (load_dotenv doesn't override a variable that's already set.)
os.environ["ODDS_API_KEY"] = ""
os.environ["LOAD_STATS"] = "false"   # and never download the real stats
os.environ["AUTO_SETTLE"] = "false"  # tests call settlement.check_once() themselves

# Let tests import main, database, routers from the backend folder.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database as db  # noqa: E402
import espn_feed  # noqa: E402
import odds_feed  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Safety net: any test that reaches the real feed fails instead of calling it."""
    def blocked(*args, **kwargs):
        raise AssertionError("A test tried to call the real Odds API")
    monkeypatch.setattr(odds_feed, "fetch_json", blocked)
    # ESPN is always on in the app, so by default it answers "no games".
    monkeypatch.setattr(espn_feed, "fetch_json", lambda path: {"events": []})
    espn_feed.reset()


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """Every test gets its own fresh database file, so tests never touch nsj_wager.db."""
    path = str(tmp_path / "test.db")
    monkeypatch.setattr(db, "DB_PATH", path)
    return path


def add_test_bets():
    """A $10 bet for Joseph and a $10 group bet with everyone. Only tests have these."""
    with db.writing() as conn:
        bet = conn.execute(
            "INSERT INTO bets (user_id, game, sport, pick, amount_cents, odds, created_at)"
            " VALUES (1, 'Panthers vs Falcons', 'NFL', 'Panthers', 1000, 2.1, ?)", (db.now(),)).lastrowid
        db.record(conn, 1, "bet_stake", -1000, bet_id=bet)
        group = conn.execute(
            "INSERT INTO group_bets (name, creator_id, game, sport, pick, odds, buy_in_cents, created_at)"
            " VALUES ('Sunday squad', 1, 'Panthers vs Falcons', 'NFL', 'Panthers', 2.1, 1000, ?)",
            (db.now(),)).lastrowid
        for member in (1, 2, 3):
            conn.execute("INSERT INTO group_bet_members VALUES (?, ?, ?)", (group, member, db.now()))
            db.record(conn, member, "group_buy_in", -1000, group_bet_id=group)


@pytest.fixture
def client(db_path):
    from fastapi.testclient import TestClient
    from main import app

    with TestClient(app) as c:  # runs startup, which creates tables + test users
        add_test_bets()
        yield c


@pytest.fixture
def h(client):
    """Log-in headers for the test users: h[1] = Joseph, h[2] = Shamar, h[3] = Navian."""
    headers = {}
    for user_id, username in ((1, "joseph"), (2, "shamar"), (3, "navian")):
        r = client.post("/auth/login", json={"username": username, "password": db.TEST_PASSWORD})
        assert r.status_code == 200, r.text
        headers[user_id] = {"Authorization": f"Bearer {r.json()['token']}"}
    return headers
