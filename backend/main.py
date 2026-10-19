"""
NSJ Wager API - starter backend.

Run it (from the backend folder, with the venv activated):
    uvicorn main:app --reload --host 0.0.0.0 --port 8000

Then open http://localhost:8000/docs to try every endpoint.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import bets, group_bets, users

app = FastAPI(title="NSJ Wager API", version="0.1.0")

# Lets the mobile app (and browsers during development) call this API.
# Tighten allow_origins before going to production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(bets.router)
app.include_router(group_bets.router)


@app.get("/health", tags=["health"])
def health():
    """Quick check that the server is up. The frontend can call this first."""
    return {"status": "ok"}
