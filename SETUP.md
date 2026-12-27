# NSJ Wager — Setup Guide

How to get NSJ Wager running on a Mac. Follow it top to bottom the first time;
after that, only **Every day** and **Sharing one backend** matter.

## What's in this repo

| Folder | What it is | Owner |
|---|---|---|
| `mobile/` | The phone app (Expo / React Native) for iPhone and Android | Joseph |
| `backend/` | The FastAPI server (Python): routes in `routers/`, data shapes in `models.py` | Navian |
| `backend/database.py` | The SQLite database and the transaction ledger | Shamar |
| `frontend/` | The original website version (React + Vite), kept as a backup | Joseph |

`backend/models.py` is the contract between the app and the server. If you change a
field there, tell the team before you push.

---

## 1. Install the tools (once per Mac)

1. **Git** — open Terminal and run `git --version`. If a popup asks to install
   developer tools, click **Install**.
2. **Python 3.13** — download the macOS installer from
   [python.org/downloads/macos](https://www.python.org/downloads/macos/) and run the `.pkg`.
   The Mac's built-in Python is 3.9, which is **too old** (the backend needs 3.10+).
3. **Node.js** — download the **LTS** installer from [nodejs.org](https://nodejs.org).
4. **VS Code** — [code.visualstudio.com](https://code.visualstudio.com).
5. **Expo Go** on your phone — free in the App Store / Google Play.
6. *(Shamar)* **DB Browser for SQLite** — [sqlitebrowser.org](https://sqlitebrowser.org),
   to look inside the database.

Close and reopen Terminal after installing, so it finds the new tools.

### Sign in to GitHub (once per Mac)

The GitHub CLI is the easiest way. It avoids password and token problems.

1. Install it from [cli.github.com](https://cli.github.com) (or `brew install gh` if you have Homebrew).
2. In Terminal run `gh auth login` and choose **GitHub.com → HTTPS → Yes → Login with a
   web browser**, then enter the code it shows.
3. Tell Git who you are, using the email on your GitHub account:
   ```bash
   git config --global user.name "Your Name"
   git config --global user.email "your-github-email@example.com"
   ```

You also need to be a collaborator on the repo. Accept the invite email from GitHub first.

## 2. Download the project (once per Mac)

```bash
cd ~
git clone https://github.com/trejohnson1121-coder/NSJ-Wager.git
cd NSJ-Wager
git checkout main
ls          # should include: backend  frontend  mobile
```

> **Always start from `main`.** The old branches (`dev`, `frontend-ui`,
> `feature/...`) only contain the first empty commit. If you check one out,
> the folders above disappear.

## 3. Run the backend

```bash
cd ~/NSJ-Wager/backend
python3.13 -m venv venv          # first time only
source venv/bin/activate         # every time — your prompt starts with (venv)
pip install -r requirements.txt  # first time, and when requirements.txt changes
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Leave this terminal open. Check it at <http://localhost:8000/health> → `{"status":"ok"}`.
Every endpoint can be tried at <http://localhost:8000/docs>.

The first start creates `backend/nsj_wager.db` with three test users:

| ID | User | Starting balance |
|---|---|---|
| 1 | Joseph | $100.00 |
| 2 | Shamar | $100.00 |
| 3 | Navian | $100.00 |

(Everyone gets a $100 sign-up bonus. A database made before this change still has the old
made-up "Panthers vs Falcons" bets; reset it, below, to clear them.)

**Logging in:** the app opens on a log-in page. Use username `joseph`, `shamar` or `navian`
with the password **`nsjwager123`**, or tap **Create account** to make a new one.
Your log-in is remembered until you tap **Log out** on Home (or after 30 days).

**Reset the database:** stop the server (Ctrl+C), run `rm nsj_wager.db`, start it again.
The database file is never committed (it's in `.gitignore`) — everyone has their own.

## Real games, players and odds (Shamar)

The app only shows real games. There are no sample games or made-up odds.

**Works right away, no key:** `backend/espn_feed.py` reads ESPN's public feed for live
NBA and NFL games (score, quarter, clock), upcoming games with DraftKings moneylines,
and every player on both teams with their stats during the game. ESPN doesn't document
this feed, so if it ever changes, check `espn` in <http://localhost:8000/games/status>.

**Needs a key: odds on players** (e.g. LeBron over/under 22.5 points), from
[The Odds API](https://the-odds-api.com):

1. Sign up for the free **Starter** plan (500 credits a month, no card) and copy your key from the email.
2. Create your `.env` and paste the key after `ODDS_API_KEY=`:
   ```bash
   cd ~/NSJ-Wager/backend
   cp .env.example .env
   open -e .env          # opens it in TextEdit
   ```
   `.env` is in `.gitignore`. **Never commit it or paste the key in GitHub.**
3. Restart the backend (Ctrl+C, then the `uvicorn` command), then open an upcoming game.
4. <http://localhost:8000/games/status> shows recent calls, credits left and any error.

**How credits are spent:** game odds use about 120 a month. Opening a game's player odds
costs up to 3, then everyone shares the saved copy for 6 hours. A daily limit
of 12 (about 4 games) keeps the month under 500. Raise `PROPS_DAILY_CREDITS` on a paid plan.

**If ESPN refuses the server** (a 403 in `/games/status`), games, odds and live games come
from The Odds API instead, so the key is required. Live scores then update about every 30
minutes, up to 8 calls a day; rosters and player stats are missing; and player odds drop to
one new game a day.

**Stats, predictions and polls:** `backend/stats.py` downloads every NBA and NFL player's game logs
every 6 hours from SportsDataverse and nflverse (free, no key, CC BY 4.0, so keep the credit line in
the app). They power last-five averages, player lists and predictions. How the predictions work, and
how accurate they were on past games, is explained at the top of that file. Polls are in
`backend/routers/polls.py`: one vote per person per game, until it starts.

**Settling:** team bets, parlays and group bets settle themselves once the final score is in
(`backend/settlement.py` checks every 5 minutes). A tie returns the stake. Picks on players,
postponed games, and bets placed before this feature still need an admin (`/bets/{id}/settle`).

Betting closes when a game starts, and finished games get their final
score. The code is in `backend/espn_feed.py`, `backend/odds_feed.py` and `backend/routers/games.py`; the table
is in `database.py`.

## 4. Run the tests

```bash
cd ~/NSJ-Wager/backend
source venv/bin/activate
pip install pytest httpx         # first time only
python -m pytest                 # should end with: 101 passed
```

Run them before every push that touches `backend/`.

## 5. Run the phone app

Open a **second** terminal (the backend keeps running in the first):

```bash
cd ~/NSJ-Wager/mobile
npm install                      # first time, and after pulling new packages
npx expo start
```

Scan the QR code: **iPhone** → Camera app; **Android** → Expo Go → Scan QR code.
Your phone and Mac must be on the **same Wi-Fi**. The app finds the backend on your
Mac automatically.

Edit any file in `mobile/src/app/(tabs)/` and save — the phone updates in about a second.
Press `w` in the Expo terminal to open the app in a browser instead.

## 6. Run the website (optional)

```bash
cd ~/NSJ-Wager/frontend
npm install                      # first time only
npm run dev                      # opens at http://localhost:5173
```

---

## Sharing one backend (Navian's Mac)

To have everyone use the same users, bets and balances, run the backend on one Mac
and point the apps at it.

**On the backend Mac:**
1. Start the backend with `--host 0.0.0.0` (step 3). If macOS asks to allow incoming
   connections for Python, click **Allow**.
2. Find its IP: System Settings → Wi-Fi → **Details** (e.g. `192.168.1.42`).

**On every other Mac:**
1. Check the connection: `curl http://192.168.1.42:8000/health` → `{"status":"ok"}`
2. Point the phone app at it:
   ```bash
   echo 'EXPO_PUBLIC_API_URL=http://192.168.1.42:8000' > ~/NSJ-Wager/mobile/.env
   cd ~/NSJ-Wager/mobile && npx expo start --clear
   ```
3. Website only: change line 4 of `frontend/src/api.ts` to that address.

`.env` is not committed — the IP changes from network to network.
Campus Wi-Fi often blocks devices from reaching each other; if `curl` hangs, have
everyone join one phone's hotspot.

---

## Putting it online (website + installable app)

The **website is the Expo app** (`mobile/`) built for the browser, so the phone app
and the website are one codebase. `frontend/` stays as the old backup.

### 1. Backend (Railway or Render, not Vercel)

The database is a SQLite **file**, and Vercel has no permanent disk, so every bet and
balance would be lost. Use a host with a persistent volume:

1. New project from this GitHub repo, **root directory `backend`**.
2. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
3. Add a **volume** mounted at `/data`.
4. Environment variables:

| Variable | Value |
|---|---|
| `NSJ_DB_PATH` | `/data/nsj_wager.db` |
| `ADMIN_KEY` | a long random secret: `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `ODDS_API_KEY` | your Odds API key |
| `ALLOWED_ORIGINS` | your website address, e.g. `https://nsj-wager.vercel.app` (add it after step 2) |
| `TEAM_USERNAMES` | your team's usernames, comma-separated, so you can test whatever your age |
| `SEED_TEST_USERS` | `false`, so the public server has no joseph/shamar/navian with the shared test password |

Check it: `https://YOUR-BACKEND/health` → `{"status":"ok"}`.

**Admin-only endpoints.** With `ADMIN_KEY` set, settling bets and `POST /games/refresh`
need the header `X-Admin-Key: <key>`; everyone else gets 403. Keep the key out of the
app and out of GitHub. The "Demo: Mark Won / Mark Lost" buttons only appear while
developing (`npx expo start`), not on the live site. On your Mac, `ADMIN_KEY` is empty,
so they keep working.

### 2. Website (Vercel)

1. vercel.com → **Add New → Project** → this repo. Set **Root Directory** to `mobile`
   (ignore the backend/frontend suggestions). `mobile/vercel.json` sets the build.
2. Environment variable: `EXPO_PUBLIC_API_URL` = your backend's `https://` address.
3. Deploy. The address is baked in at build time, so if you change it, **Redeploy**.

Every push to `main` updates the live site. Other branches get preview links.

### 3. Install it like an app

- **iPhone:** open the site in Safari → Share → **Add to Home Screen**.
- **Android:** open it in Chrome → ⋮ → **Install app**.

Icons and the install settings are in `mobile/public/` (`manifest.json`, `icon-*.png`,
`apple-touch-icon.png`, `index.html`).

**21+.** Everyone passes an age check once: at sign-up, or the next time they open an older account.
The birth date is checked and never saved. List your own usernames in `TEAM_USERNAMES`
(comma-separated, in `.env` or the server's settings) so the team can test at any age.

### 4. Make the Android app (APK)

One time: create a free account at [expo.dev](https://expo.dev), then on a Mac:

```bash
cd ~/NSJ-Wager/mobile
npm install
npx eas-cli@latest login
npx eas-cli@latest init                                   # links the project; commit the change to app.json
```

Every time you want a new version:

```bash
npx eas-cli@latest build --platform android --profile preview
```

Say **yes** when it offers to create a keystore. When it finishes it prints a link: open it on an
Android phone to install. Settings are in `mobile/eas.json`, including the backend address.
For Google Play, use `--profile production` instead. The stores also ask for a privacy policy
link: `https://nsj-wager-mobile.vercel.app/privacy`.

**Accounts.** People create their own account on the log-in page. Passwords are stored
only as scrypt hashes, and the app sends a log-in token with every request. Placing bets,
deposits/withdrawals, group bets and the Wallet ledger only work for your own account
(`backend/auth.py`, `backend/routers/auth.py`).

---

## Every day: the Git workflow

```bash
cd ~/NSJ-Wager
git checkout main
git pull                                  # get everyone's latest work
git checkout -b yourname/what-youre-doing # e.g. navian/login
# ...code, test...
git add <the folders you changed>
git commit -m "Short description of the change"
git push -u origin yourname/what-youre-doing
```

Then on GitHub click **Compare & pull request** to merge it into `main`. Pull before you
start and push when you finish, so nobody's work collides.

Never commit `venv/`, `node_modules/`, `.env` or `*.db` — `.gitignore` already skips them.

---

## Troubleshooting

| You see | Fix |
|---|---|
| `TypeError: unsupported operand type(s) for \|` when starting the backend | Python is too old. Install 3.13, then `rm -rf venv` and redo step 3 |
| `[Errno 48] Address already in use` | An old backend is still running: `lsof -ti :8000 \| xargs kill` |
| `command not found: npm` | Install Node.js (step 1), then open a new terminal |
| `command not found: python` | Use `python3.13` outside the venv; `python` only exists after `source venv/bin/activate` |
| `no such file or directory` on `cd` | You're in the wrong folder. `cd ~/NSJ-Wager` first, then `ls` |
| Folders missing after `git pull` | You're on an old branch. `git checkout main && git pull` |
| `git push` rejected | Someone pushed first: `git pull --no-rebase`, then push (if an editor opens, type `:wq` and Enter) |
| App shows "Can't reach the backend" | The address it shows is where it looked. Check the backend is running with `--host 0.0.0.0` and both devices are on the same Wi-Fi |
| No games in the Sports tab | Check <http://localhost:8000/games/status> for an error under `espn`, then restart the backend |
| Player odds say they aren't turned on | Add `ODDS_API_KEY` to `backend/.env` (or the server's settings) and restart |
| `ModuleNotFoundError: No module named 'dotenv'` | `pip install -r requirements.txt` again (a new package was added) |
| A new database column doesn't appear | Existing database files keep their old tables. Delete `nsj_wager.db` and restart |
| "Wrong username or password" for a test user | Password is `nsjwager123`. Still failing? Delete `nsj_wager.db` and restart the backend |
| "Please log in" errors from `/docs` | Call `POST /auth/login` first, copy the `token`, and send it as `Authorization: Bearer <token>` |
