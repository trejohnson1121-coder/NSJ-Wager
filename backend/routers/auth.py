"""Sign up, log in, log out. How passwords and tokens work: see auth.py."""
import sqlite3

from fastapi import APIRouter, Depends, Header, HTTPException

import auth
import database as db
from models import LogIn, Session, SignUp, User
from routers.users import load_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=Session, status_code=201)
def sign_up(data: SignUp):
    """Creates an account (with the fake starting balance) and logs it in."""
    username = data.username.strip().lower()
    try:
        with db.writing() as conn:
            user_id = db.create_user(conn, username, data.display_name.strip(),
                                     auth.hash_password(data.password))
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
