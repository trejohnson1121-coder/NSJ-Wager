"""Accounts and log-in (auth.py, routers/auth.py)."""
import database as db

NEW = {"username": "Maya_22", "display_name": "Maya", "password": "correct-horse",
       "birth_date": "1990-01-01"}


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
    assert client.get("/users/2", headers=h[2]).json()["balance"] == 90                            # nothing moved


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
        with db.reading() as conn:
            assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        assert c.post("/auth/login", json={"username": "joseph", "password": db.TEST_PASSWORD}).status_code == 401


# ---------- 21+ ----------

def birthday(years_ago, days=0):
    from datetime import date, timedelta
    today = date.today()
    return str(date(today.year - years_ago, today.month, min(today.day, 28)) + timedelta(days=days))


def test_must_be_21_to_sign_up(client):
    young = client.post("/auth/signup", json={**NEW, "birth_date": birthday(21, days=5)})
    assert young.status_code == 403 and "21" in young.json()["detail"]
    assert client.post("/auth/signup", json={k: v for k, v in NEW.items() if k != "birth_date"}).status_code == 422
    ok = client.post("/auth/signup", json={**NEW, "birth_date": birthday(22)})
    assert ok.status_code == 201 and ok.json()["user"]["age_confirmed"] is True


def test_21st_birthday_counts():
    from datetime import date

    from auth import is_old_enough
    assert is_old_enough(date(2005, 12, 26), today=date(2026, 12, 26))
    assert not is_old_enough(date(2005, 12, 27), today=date(2026, 12, 26))
    assert is_old_enough(date(2004, 2, 29), today=date(2025, 3, 1))


def test_birth_date_is_not_saved(client, db_path):
    client.post("/auth/signup", json={**NEW, "birth_date": "1987-06-05"})
    assert b"1987-06-05" not in open(db_path, "rb").read()


def test_older_accounts_confirm_before_betting(client, h, monkeypatch):
    with db.writing() as conn:
        conn.execute("UPDATE users SET age_confirmed_at = NULL WHERE id = 2")
    assert client.get("/users/2", headers=h[2]).json()["age_confirmed"] is False
    deposit = {"url": "/users/2/deposit", "json": {"amount": 5}, "headers": h[2]}
    assert client.post(**deposit).status_code == 403
    monkeypatch.setenv("TEAM_USERNAMES", "someone, Shamar")          # the team can always test
    assert client.post(**deposit).status_code == 200
    monkeypatch.delenv("TEAM_USERNAMES")
    young = client.post("/auth/confirm-age", json={"birth_date": birthday(19)}, headers=h[2])
    assert young.status_code == 403 and client.post(**deposit).status_code == 403
    assert client.post("/auth/confirm-age", json={"birth_date": "1990-01-01"}, headers=h[2]).json()["age_confirmed"]
    assert client.post(**deposit).status_code == 200


# ---------- Privacy ----------

def test_other_peoples_money_and_bets_are_private(client, h):
    for url in ("/users", "/users/1", "/bets", "/bets/1", "/group-bets", "/group-bets/1"):
        assert client.get(url).status_code == 401, url
    assert client.get("/users/1", headers=h[2]).status_code == 403
    assert client.get("/bets/1", headers=h[2]).status_code == 403
    assert client.get("/bets?user_id=1", headers=h[2]).status_code == 403
    assert client.get("/bets", headers=h[2]).json() == []
    assert set(client.get("/users", headers=h[2]).json()[0]) == {"id", "username", "display_name"}


def test_delete_account(client, h):
    new = client.post("/auth/signup", json=NEW).json()
    me, uid = bearer(new["token"]), new["user"]["id"]
    client.post("/group-bets/1/join", json={"user_id": uid}, headers=me)
    assert client.post("/auth/delete-account", json={"password": "wrong-one"}, headers=me).status_code == 400
    assert client.post("/auth/delete-account", json={"password": NEW["password"]}, headers=me).status_code == 204
    assert client.get("/auth/me", headers=me).status_code == 401
    assert client.post("/auth/login", json={"username": "maya_22", "password": NEW["password"]}).status_code == 401
    gone = [u for u in client.get("/users", headers=h[1]).json() if u["id"] == uid][0]
    assert (gone["username"], gone["display_name"]) == (f"deleted-{uid}", "Deleted user")
    assert uid in client.get("/group-bets/1", headers=h[1]).json()["members"]   # friends' bet still works
    client.post("/group-bets/1/settle", json={"status": "won"})
    assert client.post("/auth/signup", json=NEW).status_code == 201             # the name is free again
