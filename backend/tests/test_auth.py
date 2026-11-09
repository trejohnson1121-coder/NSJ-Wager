"""Accounts and log-in (auth.py, routers/auth.py)."""
import database as db

NEW = {"username": "Maya_22", "display_name": "Maya", "password": "correct-horse"}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_sign_up_then_log_in(client):
    r = client.post("/auth/signup", json=NEW)
    assert r.status_code == 201
    assert r.json()["user"]["username"] == "maya_22" and r.json()["user"]["balance"] == 100
    assert client.get("/auth/me", headers=bearer(r.json()["token"])).json()["display_name"] == "Maya"

    r = client.post("/auth/login", json={"username": "MAYA_22", "password": "correct-horse"})
    assert r.status_code == 200 and r.json()["user"]["username"] == "maya_22"


def test_passwords_are_not_stored(client, db_path):
    import sqlite3

    client.post("/auth/signup", json=NEW)
    stored = sqlite3.connect(db_path).execute(
        "SELECT password_hash FROM users WHERE username = 'maya_22'").fetchone()[0]
    assert "correct-horse" not in stored and stored.startswith("scrypt$")


def test_wrong_password_and_unknown_user_get_the_same_answer(client):
    client.post("/auth/signup", json=NEW)
    wrong = client.post("/auth/login", json={"username": "maya_22", "password": "nope-nope"})
    nobody = client.post("/auth/login", json={"username": "ghost", "password": "nope-nope"})
    assert wrong.status_code == nobody.status_code == 401
    assert wrong.json() == nobody.json()


def test_sign_up_rules(client):
    assert client.post("/auth/signup", json={**NEW, "password": "short"}).status_code == 422
    assert client.post("/auth/signup", json={**NEW, "username": "no spaces"}).status_code == 422
    assert client.post("/auth/signup", json={**NEW, "username": "joseph"}).status_code == 409


def test_must_be_logged_in_to_bet_or_move_money(client):
    bet = {"user_id": 2, "game": "A vs B", "sport": "NBA", "pick": "A", "amount": 5, "odds": 2}
    assert client.post("/bets", json=bet).status_code == 401
    assert client.post("/users/2/deposit", json={"amount": 5}).status_code == 401
    assert client.get("/users/2/transactions").status_code == 401
    assert client.post("/bets", json=bet, headers={"Authorization": "Bearer made-up"}).status_code == 401


def test_cannot_act_for_someone_else(client, h):
    bet = {"user_id": 2, "game": "A vs B", "sport": "NBA", "pick": "A", "amount": 5, "odds": 2}
    assert client.post("/bets", json=bet, headers=h[3]).status_code == 403          # Navian betting as Shamar
    assert client.post("/users/2/withdraw", json={"amount": 5}, headers=h[3]).status_code == 403
    assert client.get("/users/2/transactions", headers=h[3]).status_code == 403
    assert client.post("/group-bets/1/join", json={"user_id": 2}, headers=h[3]).status_code == 403
    assert client.get("/users/2").json()["balance"] == 90                            # nothing moved


def test_log_out_ends_the_session(client, h):
    assert client.get("/auth/me", headers=h[1]).status_code == 200
    assert client.post("/auth/logout", headers=h[1]).status_code == 204
    assert client.get("/auth/me", headers=h[1]).status_code == 401


def test_old_databases_get_the_password_column(db_path):
    """A nsj_wager.db made before log-in existed keeps working after the update."""
    import sqlite3

    from fastapi.testclient import TestClient
    from main import app

    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE,
                            display_name TEXT NOT NULL, created_at TEXT NOT NULL);
        INSERT INTO users VALUES (1, 'joseph', 'Joseph', '2026-01-01T00:00:00+00:00');
    """)
    conn.close()
    with TestClient(app) as c:
        r = c.post("/auth/login", json={"username": "joseph", "password": db.TEST_PASSWORD})
        assert r.status_code == 200


def test_no_test_users_on_the_real_server(db_path, monkeypatch):
    from fastapi.testclient import TestClient
    from main import app

    monkeypatch.setenv("SEED_TEST_USERS", "false")
    with TestClient(app) as c:
        assert c.get("/users").json() == []
        assert c.post("/auth/login", json={"username": "joseph", "password": db.TEST_PASSWORD}).status_code == 401
