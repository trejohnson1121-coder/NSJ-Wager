"""
NSJ Wager API - starter backend.

Run it (from the backend folder, with the venv activated):
    uvicorn main:app --reload --host 0.0.0.0 --port 8000

Then open http://localhost:8000/docs to try every endpoint.

Data is saved in backend/nsj_wager.db (SQLite). Delete that file to reset
back to the test users.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import database as db
from routers import bets, group_bets, users, wallet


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


@app.get("/health", tags=["health"])
def health():
    """Quick check that the server is up. The frontend can call this first."""
    return {"status": "ok"}
