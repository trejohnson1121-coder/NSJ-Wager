"""
NSJ Wager API - starter backend.

Run it (from the backend folder, with the venv activated):
    uvicorn main:app --reload --host 0.0.0.0 --port 8000

Then open http://localhost:8000/docs to try every endpoint.

Data is saved in backend/nsj_wager.db (SQLite). Delete that file to reset
back to the test users.

Real games and odds: put ODDS_API_KEY=... in backend/.env (see odds_feed.py).
"""
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()  # reads backend/.env (ODDS_API_KEY etc.) before anything else runs

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware

import database as db  # noqa: E402
import settlement  # noqa: E402
import stats  # noqa: E402
from routers import auth, bets, games, group_bets, polls, users, wallet  # noqa: E402


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()  # create tables + test data the first time
    settlement.refund_sample_bets()
    stop = settlement.start() if os.environ.get("AUTO_SETTLE", "true").lower() != "false" else None
    stop_stats = stats.start() if os.environ.get("LOAD_STATS", "true").lower() != "false" else None
    yield
    for event in (stop, stop_stats):
        if event:
            event.set()


app = FastAPI(title="NSJ Wager API", version="0.2.0", lifespan=lifespan)

# Which websites may call this API from a browser. Locally that's everything ("*").
# When deployed, set ALLOWED_ORIGINS to your website's address(es), comma-separated:
#   ALLOWED_ORIGINS=https://nsj-wager.vercel.app
# (The phone apps aren't browsers, so this doesn't affect them.)
ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(wallet.router)
app.include_router(bets.router)
app.include_router(group_bets.router)
app.include_router(games.router)
app.include_router(polls.router)


@app.get("/health", tags=["health"])
def health():
    """Quick check that the server is up. The frontend can call this first."""
    return {"status": "ok"}
