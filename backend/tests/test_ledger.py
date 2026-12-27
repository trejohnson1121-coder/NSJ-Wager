"""
Run from the backend folder:   python -m pytest
(first time only:  pip install pytest httpx)
"""
import sqlite3

import pytest

import database as db


def balance(client, user_id):
    with db.reading() as conn:
        return db.to_dollars(db.balance_cents(conn, user_id))


def ledger(client, user_id):
    # The ledger is private, so log in as that user to read it.
    r = client.post("/auth/login", json={"username": ["", "joseph", "shamar", "navian"][user_id],
                                         "password": db.TEST_PASSWORD})
    token = r.json()["token"]
    return client.get(f"/users/{user_id}/transactions", headers={"Authorization": f"Bearer {token}"}).json()


def test_seed_balances_come_from_the_ledger(client):
    # $100 sign-up bonus, minus the $10 bet from conftest.py and $10 group buy-in for Joseph
    assert balance(client, 1) == 80
    assert balance(client, 2) == 90
    assert balance(client, 3) == 90
    for user_id in (1, 2, 3):
        assert round(sum(t["amount"] for t in ledger(client, user_id)), 2) == balance(client, user_id)


def test_placing_a_bet_records_the_stake(client, h):
    r = client.post("/bets", json={"user_id": 2, "game": "A vs B", "sport": "NBA",
                                   "pick": "A", "amount": 10, "odds": 1.7143}, headers=h[2])
    assert r.status_code == 201
    assert balance(client, 2) == 80
    newest = ledger(client, 2)[0]
    assert newest["type"] == "bet_stake" and newest["amount"] == -10 and newest["bet_id"] == r.json()["id"]


def test_cannot_bet_more_than_balance_and_nothing_is_saved(client, h):
    before = len(ledger(client, 2))
    r = client.post("/bets", json={"user_id": 2, "game": "A vs B", "sport": "NBA",
                                   "pick": "A", "amount": 500, "odds": 2}, headers=h[2])
    assert r.status_code == 400
    assert len(ledger(client, 2)) == before
    assert client.get("/bets?user_id=2", headers=h[2]).json() == []


def test_winning_bet_pays_stake_times_odds_once(client, h):
    bet = client.post("/bets", json={"user_id": 2, "game": "A vs B", "sport": "NBA",
                                     "pick": "A", "amount": 10, "odds": 1.7143}, headers=h[2]).json()
    assert client.post(f"/bets/{bet['id']}/settle", json={"status": "won"}).status_code == 200
    assert balance(client, 2) == 97.14          # 80 + 17.14
    again = client.post(f"/bets/{bet['id']}/settle", json={"status": "won"})
    assert again.status_code == 400             # can't be paid twice
    assert balance(client, 2) == 97.14


def test_losing_bet_pays_nothing(client, h):
    bet = client.post("/bets", json={"user_id": 3, "game": "A vs B", "sport": "NBA",
                                     "pick": "A", "amount": 10, "odds": 2}, headers=h[3]).json()
    client.post(f"/bets/{bet['id']}/settle", json={"status": "lost"})
    assert balance(client, 3) == 80


def test_deposit_and_withdraw(client, h):
    assert client.post("/users/2/deposit", json={"amount": 25.5}, headers=h[2]).json()["balance"] == 115.5
    assert client.post("/users/2/withdraw", json={"amount": 15.5}, headers=h[2]).json()["balance"] == 100
    assert client.post("/users/2/withdraw", json={"amount": 1000}, headers=h[2]).status_code == 400
    assert client.post("/users/2/deposit", json={"amount": -5}, headers=h[2]).status_code == 422
    types = [t["type"] for t in ledger(client, 2)[:2]]
    assert types == ["withdrawal", "deposit"]


def test_cents_add_up_exactly(client, h):
    for _ in range(3):
        client.post("/users/2/deposit", json={"amount": 0.1}, headers=h[2])
    assert balance(client, 2) == 90.3  # floats alone would give 90.30000000000001


def test_sign_up_gives_starting_balance(client):
    r = client.post("/auth/signup", json={"username": "Tester", "display_name": "Test User",
                                          "password": "longenough", "birth_date": "1990-01-01"})
    assert r.status_code == 201
    user = r.json()["user"]
    assert user["balance"] == 100 and user["username"] == "tester"
    again = client.post("/auth/signup", json={"username": "tester", "display_name": "x", "password": "longenough", "birth_date": "1990-01-01"})
    assert again.status_code == 409


def test_group_bet_flow(client, h):
    g = client.post("/group-bets", json={"name": "Friday", "creator_id": 2, "game": "A vs B",
                                         "sport": "NFL", "pick": "A", "odds": 2.5, "buy_in": 10},
                    headers=h[2]).json()
    assert g["members"] == [2] and g["total_amount"] == 10
    g = client.post(f"/group-bets/{g['id']}/join", json={"user_id": 3}, headers=h[3]).json()
    assert g["members"] == [2, 3] and g["total_amount"] == 20
    assert client.post(f"/group-bets/{g['id']}/join", json={"user_id": 3}, headers=h[3]).status_code == 409
    client.post(f"/group-bets/{g['id']}/settle", json={"status": "won"})
    assert balance(client, 2) == 105   # 90 - 10 + 25
    assert balance(client, 3) == 105
    assert client.post(f"/group-bets/{g['id']}/join", json={"user_id": 1}, headers=h[1]).status_code == 400


def test_ledger_rows_cannot_be_changed_or_deleted(client, db_path):
    conn = sqlite3.connect(db_path)
    with pytest.raises(sqlite3.DatabaseError, match="permanent"):
        conn.execute("UPDATE transactions SET amount_cents = 999999 WHERE id = 1")
    with pytest.raises(sqlite3.DatabaseError, match="permanent"):
        conn.execute("DELETE FROM transactions WHERE id = 1")
    conn.close()


def test_data_survives_a_restart(db_path):
    from fastapi.testclient import TestClient
    from main import app

    with TestClient(app) as c:
        token = c.post("/auth/login", json={"username": "shamar", "password": db.TEST_PASSWORD}).json()["token"]
        c.post("/users/2/deposit", json={"amount": 50}, headers={"Authorization": f"Bearer {token}"})
    with TestClient(app) as c:          # "restart" the server on the same database file
        assert balance(c, 2) == 150
        assert len(c.get("/users", headers={"Authorization": f"Bearer {token}"}).json()) == 3   # test data isn't added twice


def test_frontend_contract_still_works(client, h):
    """The exact calls the current React app makes."""
    assert client.get("/health").json() == {"status": "ok"}
    user = client.get("/users/1", headers=h[1]).json()
    assert set(user) == {"id", "username", "display_name", "balance", "age_confirmed"}
    bets = client.get("/bets?user_id=1", headers=h[1]).json()
    assert bets[0]["pick"] == "Panthers" and bets[0]["amount"] == 10 and bets[0]["odds"] == 2.1
    assert client.get("/group-bets", headers=h[1]).json()[0]["members"] == [1, 2, 3]


# ---------- Admin-only endpoints (admin.py) ----------

def _pending_bet(client, h):
    return client.post("/bets", json={
        "user_id": 2, "game": "A vs B", "sport": "NBA", "pick": "A", "amount": 5, "odds": 2.0,
    }, headers=h[2]).json()


def test_settle_is_open_when_no_admin_key_is_set(client, h, monkeypatch):
    monkeypatch.delenv("ADMIN_KEY", raising=False)
    bet = _pending_bet(client, h)
    assert client.post(f"/bets/{bet['id']}/settle", json={"status": "won"}).status_code == 200


def test_admin_key_locks_settling_and_refresh(client, h, monkeypatch):
    monkeypatch.setenv("ADMIN_KEY", "s3cret")
    bet = _pending_bet(client, h)
    url = f"/bets/{bet['id']}/settle"

    assert client.post(url, json={"status": "won"}).status_code == 403
    assert client.post(url, json={"status": "won"}, headers={"X-Admin-Key": "wrong"}).status_code == 403
    assert client.post("/group-bets/1/settle", json={"status": "won"}).status_code == 403
    assert client.post("/games/refresh").status_code == 403
    # Nothing was paid out by the refused calls.
    assert client.get(f"/bets/{bet['id']}", headers=h[2]).json()["status"] == "pending"

    ok = client.post(url, json={"status": "won"}, headers={"X-Admin-Key": "s3cret"})
    assert ok.status_code == 200 and ok.json()["status"] == "won"
    # Ordinary endpoints still work without the key.
    assert client.get("/games").status_code == 200
