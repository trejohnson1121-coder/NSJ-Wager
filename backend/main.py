"""
NSJ Wager API - starter backend.

Run it (from the backend folder, with the venv activated):
    uvicorn main:app --reload --host 0.0.0.0 --port 8000

Then open http://localhost:8000/docs to try every endpoint.

Data is saved in backend/nsj_wager.db (SQLite). Delete that file to reset
back to the test users.

Real games and odds: put ODDS_API_KEY=... in backend/.env (see odds_feed.py).
"""
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()  # reads backend/.env (ODDS_API_KEY etc.) before anything else runs

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware

import database as db  # noqa: E402
from routers import bets, games, group_bets, users, wallet  # noqa: E402


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()  # create tables + test data the first time
    yield


app = FastAPI(title="NSJ Wager API", version="0.2.0", lifespan=lifespan)

# Lets the mobile app (and browsers during development) call this API.
# Tighten allow_origins before going to production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(wallet.router)
app.include_router(bets.router)
app.include_router(group_bets.router)
app.include_router(games.router)


@app.get("/health", tags=["health"])
def health():
    """Quick check that the server is up. The frontend can call this first."""
    return {"status": "ok"}
