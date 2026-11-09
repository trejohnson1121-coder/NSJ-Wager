"""
Admin-only endpoints (settling bets, forcing an odds refresh).

Set ADMIN_KEY in the server's environment (backend/.env locally, or the host's
settings when deployed). Then those endpoints need the header
    X-Admin-Key: <your key>
and everyone else gets 403. Example with curl:
    curl -X POST https://YOUR-BACKEND/bets/1/settle \
         -H "X-Admin-Key: YOUR_KEY" -H "Content-Type: application/json" \
         -d '{"status": "won"}'

When ADMIN_KEY is empty (local development), the endpoints stay open so the
"Demo: Mark Won / Mark Lost" buttons keep working. ALWAYS set it when deployed.
"""
import hmac
import os

from fastapi import Header, HTTPException


def require_admin(x_admin_key: str | None = Header(default=None)) -> None:
    expected = os.environ.get("ADMIN_KEY", "")
    if not expected:
        return  # local development: no key set, so everything is allowed
    if not x_admin_key or not hmac.compare_digest(x_admin_key, expected):
        raise HTTPException(403, "Admin only")
