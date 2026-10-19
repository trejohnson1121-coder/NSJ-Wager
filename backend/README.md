# NSJ Wager – Backend

Python + FastAPI API for the NSJ Wager app.

## First-time setup (Mac)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run it

```bash
cd backend
source venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Open http://localhost:8000/docs to see and test every endpoint.

## Files

| File | What it's for |
|---|---|
| `main.py` | Starts the app, turns on CORS, plugs in the routers |
| `models.py` | Shapes of User, Bet, GroupBet (the team's shared contract) |
| `database.py` | Fake in-memory data (resets on restart) |
| `routers/users.py` | `/users` endpoints |
| `routers/bets.py` | `/bets` endpoints |
| `routers/group_bets.py` | `/group-bets` endpoints |

## Endpoints

- `GET /health`
- `GET /users`, `GET /users/{id}`, `POST /users`
- `GET /bets` (optional `?user_id=`), `GET /bets/{id}`, `POST /bets`, `POST /bets/{id}/settle`
- `GET /group-bets`, `GET /group-bets/{id}`, `POST /group-bets`, `POST /group-bets/{id}/join`, `POST /group-bets/{id}/settle`

## Connecting from the phone app

Use your Mac's IP, not `localhost` (find it with `ipconfig getifaddr en0`):

```js
const API_URL = "http://192.168.x.x:8000";
```

- iOS simulator: `http://localhost:8000` works
- Android emulator: `http://10.0.2.2:8000`
- Real phone: same Wi-Fi as the Mac

## Next steps

- Swap `database.py` for a real database (SQLite → PostgreSQL)
- Add login/auth
- Pull real games and odds from a sports data API
