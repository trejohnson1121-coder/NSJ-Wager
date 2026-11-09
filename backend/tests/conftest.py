import os
import sys

import pytest

# Tests must never use a real API key from backend/.env, so they never spend
# Odds API credits. (load_dotenv doesn't override a variable that's already set.)
os.environ["ODDS_API_KEY"] = ""

# Let tests import main, database, routers from the backend folder.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database as db  # noqa: E402
import odds_feed  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Safety net: any test that reaches the real feed fails instead of calling it."""
    def blocked(*args, **kwargs):
        raise AssertionError("A test tried to call the real Odds API")
    monkeypatch.setattr(odds_feed, "fetch_json", blocked)


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """Every test gets its own fresh database file, so tests never touch nsj_wager.db."""
    path = str(tmp_path / "test.db")
    monkeypatch.setattr(db, "DB_PATH", path)
    return path


@pytest.fixture
def client(db_path):
    from fastapi.testclient import TestClient
    from main import app

    with TestClient(app) as c:  # runs startup, which creates tables + test users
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
