"""
Accounts: passwords and log-in sessions.

PASSWORDS are never stored. We store a scrypt hash ("scrypt$salt$hash"): a slow,
salted one-way scramble, so even someone with the database file can't read them.

SESSIONS: logging in creates a random token. The app keeps it and sends it on
every request as   Authorization: Bearer <token>   . The database only keeps a
SHA-256 of the token, so a copied database can't be used to log in as anyone.
Tokens last SESSION_DAYS; logging out deletes it.

Endpoints that act for a user (placing bets, wallet, group bets, the ledger)
use current_user_id() to find out who is logged in, and only let people act
for themselves.
"""
import hashlib
import hmac
import os
import secrets
from datetime import date, datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException

import database as db

SESSION_DAYS = 30
MINIMUM_AGE = 21

# scrypt settings (16 MB of memory per hash: slow for attackers, fast enough for us)
_N, _R, _P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=64 * 1024 * 1024)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored or not stored.startswith("scrypt$"):
        return False
    _, salt_hex, digest_hex = stored.split("$")
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex),
                            n=_N, r=_R, p=_P, maxmem=64 * 1024 * 1024)
    return hmac.compare_digest(digest.hex(), digest_hex)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(conn, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (_token_hash(token), user_id, db.now(), expires.isoformat(timespec="seconds")),
    )
    return token


def delete_session(conn, token: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))


def bearer_token(authorization: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip() or None
    return None


def current_user_id(authorization: str | None = Header(default=None)) -> int:
    """FastAPI dependency: the logged-in user's id, or 401 if not logged in."""
    token = bearer_token(authorization)
    if token:
        with db.reading() as conn:
            row = conn.execute(
                "SELECT user_id FROM sessions WHERE token_hash = ? AND expires_at > ?",
                (_token_hash(token), db.now()),
            ).fetchone()
        if row:
            return row["user_id"]
    raise HTTPException(401, "Please log in", headers={"WWW-Authenticate": "Bearer"})


# ---------- 21+ ----------

def is_old_enough(birth_date: date, today: date | None = None) -> bool:
    today = today or datetime.now(timezone.utc).date()
    had_birthday = (today.month, today.day) >= (birth_date.month, birth_date.day)
    return today.year - birth_date.year - (0 if had_birthday else 1) >= MINIMUM_AGE


def team_usernames() -> set[str]:
    """The people building the app, who need to test it whatever their age. Set TEAM_USERNAMES on the server."""
    return {u.strip().lower() for u in os.environ.get("TEAM_USERNAMES", "").split(",") if u.strip()}


def age_confirmed(row) -> bool:
    return row["age_confirmed_at"] is not None or row["username"] in team_usernames()


def adult_user_id(me: int = Depends(current_user_id)) -> int:
    """Like current_user_id, but also requires the 21+ check. Use it for anything to do with betting."""
    with db.reading() as conn:
        row = conn.execute("SELECT username, age_confirmed_at FROM users WHERE id = ?", (me,)).fetchone()
    if not age_confirmed(row):
        raise HTTPException(403, f"Confirm that you're {MINIMUM_AGE} or older first")
    return me


def must_be(user_id: int, me: int) -> None:
    """Only let people act for themselves."""
    if user_id != me:
        raise HTTPException(403, "You can only do this for your own account")
