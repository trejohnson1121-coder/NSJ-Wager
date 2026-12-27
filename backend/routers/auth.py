"""Sign up, log in, log out. How passwords and tokens work: see auth.py."""
import sqlite3

from fastapi import APIRouter, Depends, Header, HTTPException

import auth
import database as db
from models import ConfirmAge, DeleteAccount, LogIn, Session, SignUp, User
from routers.users import load_user

router = APIRouter(prefix="/auth", tags=["auth"])


def _check_age(birth_date) -> None:
    """Only whether they passed is kept, never the date itself."""
    if not auth.is_old_enough(birth_date):
        raise HTTPException(403, f"You must be {auth.MINIMUM_AGE} or older to use NSJ Wager")


@router.post("/signup", response_model=Session, status_code=201)
def sign_up(data: SignUp):
    """Creates an account (with the fake starting balance) and logs it in."""
    _check_age(data.birth_date)
    username = data.username.strip().lower()
    try:
        with db.writing() as conn:
            user_id = db.create_user(conn, username, data.display_name.strip(),
                                     auth.hash_password(data.password))
            conn.execute("UPDATE users SET age_confirmed_at = ? WHERE id = ?", (db.now(), user_id))
            token = auth.create_session(conn, user_id)
            return Session(token=token, user=load_user(conn, user_id))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "That username is taken")


@router.post("/login", response_model=Session)
def log_in(data: LogIn):
    with db.writing() as conn:
        row = conn.execute(
            "SELECT id, password_hash FROM users WHERE username = ?", (data.username.strip().lower(),)
        ).fetchone()
        # Same message either way, so nobody can find out which usernames exist.
        if not row or not auth.verify_password(data.password, row["password_hash"]):
            raise HTTPException(401, "Wrong username or password")
        token = auth.create_session(conn, row["id"])
        return Session(token=token, user=load_user(conn, row["id"]))


@router.post("/logout", status_code=204)
def log_out(authorization: str | None = Header(default=None)):
    token = auth.bearer_token(authorization)
    if token:
        with db.writing() as conn:
            auth.delete_session(conn, token)


@router.get("/me", response_model=User)
def me(user_id: int = Depends(auth.current_user_id)):
    """Who is logged in. The app calls this on start to check its saved token still works."""
    with db.reading() as conn:
        return load_user(conn, user_id)


@router.post("/confirm-age", response_model=User)
def confirm_age(data: ConfirmAge, user_id: int = Depends(auth.current_user_id)):
    """For accounts made before the 21+ check existed."""
    _check_age(data.birth_date)
    with db.writing() as conn:
        conn.execute("UPDATE users SET age_confirmed_at = ? WHERE id = ?", (db.now(), user_id))
        return load_user(conn, user_id)


@router.post("/delete-account", status_code=204)
def delete_account(data: DeleteAccount, user_id: int = Depends(auth.current_user_id)):
    """
    Permanently removes everything that identifies someone: username, display name, password,
    log-ins and poll votes. Bets and ledger rows stay, tied only to "Deleted user", because the
    ledger can't be edited and other members' group bets depend on them.
    """
    with db.writing() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
        if not auth.verify_password(data.password, row["password_hash"]):
            raise HTTPException(400, "That password isn't right")
        # The hyphen isn't allowed in real usernames, so this can't clash with anyone.
        conn.execute(
            "UPDATE users SET username = ?, display_name = 'Deleted user', password_hash = NULL,"
            " age_confirmed_at = NULL WHERE id = ?", (f"deleted-{user_id}", user_id))
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM poll_votes WHERE user_id = ?", (user_id,))
