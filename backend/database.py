"""
SQLite database + transaction ledger.

Replaces the old in-memory dictionaries, so data now survives server restarts.
The database is one file: backend/nsj_wager.db (created automatically on startup).
Delete that file to reset everything back to the test users.

THE LEDGER (the most important idea in this file)
-------------------------------------------------
We never store a balance and edit it. Every money movement is its own row in the
`transactions` table: a $100 sign-up bonus is +10000, a $10 bet is -1000, a $21
payout is +2100. A user's balance is the SUM of their rows. Rows can never be
changed or deleted (the database itself refuses), so the history is always a
complete, auditable record. This is how real-money apps work.

MONEY IS STORED IN CENTS
------------------------
Amounts are whole numbers of cents (1000 = $10.00). Floats can't represent money
exactly (0.1 + 0.2 = 0.30000000000000004), and errors like that add up.
The API still sends and receives dollars; the routers convert at the edges.
"""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

DB_PATH = os.environ.get("NSJ_DB_PATH") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "nsj_wager.db"
)

STARTING_BALANCE_CENTS = 100_00  # fake $100 every new user starts with

# Every kind of money movement the app knows about.
# Negative amounts take money out of a user's balance, positive ones add to it.
TX_TYPES = (
    "signup_bonus",   # +  fake starting money
    "deposit",        # +  simulated deposit
    "withdrawal",     # -  simulated withdrawal
    "bet_stake",      # -  money put on a bet
    "bet_payout",     # +  winnings from a bet (stake + profit)
    "group_buy_in",   # -  joining a group bet
    "group_payout",   # +  a member's share of a winning group bet
)

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    username      TEXT    NOT NULL UNIQUE,
    display_name  TEXT    NOT NULL,
    created_at    TEXT    NOT NULL,
    password_hash TEXT,                   -- see auth.py; NULL = can't log in
    age_confirmed_at TEXT                 -- when they confirmed being 21+ (the birth date is never saved)
);

-- Log-in sessions (see auth.py). Only a hash of each token is stored.
CREATE TABLE IF NOT EXISTS sessions (
    token_hash    TEXT    PRIMARY KEY,
    user_id       INTEGER NOT NULL REFERENCES users(id),
    created_at    TEXT    NOT NULL,
    expires_at    TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS bets (
    id            INTEGER PRIMARY KEY,
    user_id       INTEGER NOT NULL REFERENCES users(id),
    game          TEXT    NOT NULL,
    sport         TEXT    NOT NULL,
    pick          TEXT    NOT NULL,
    amount_cents  INTEGER NOT NULL CHECK (amount_cents > 0),
    odds          REAL    NOT NULL CHECK (odds > 1),          -- decimal odds, e.g. 2.1
    status        TEXT    NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'won', 'lost')),
    created_at    TEXT    NOT NULL,
    settled_at    TEXT,
    refunded      INTEGER NOT NULL DEFAULT 0  -- 1 = tie: stake returned (status is 'won')
);

CREATE TABLE IF NOT EXISTS group_bets (
    id            INTEGER PRIMARY KEY,
    name          TEXT    NOT NULL,
    creator_id    INTEGER NOT NULL REFERENCES users(id),
    game          TEXT    NOT NULL,
    sport         TEXT    NOT NULL,
    pick          TEXT    NOT NULL,
    odds          REAL    NOT NULL CHECK (odds > 1),
    buy_in_cents  INTEGER NOT NULL CHECK (buy_in_cents > 0),
    status        TEXT    NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'won', 'lost')),
    created_at    TEXT    NOT NULL,
    settled_at    TEXT,
    refunded      INTEGER NOT NULL DEFAULT 0  -- 1 = tie: stake returned (status is 'won')
);

CREATE TABLE IF NOT EXISTS group_bet_members (
    group_bet_id  INTEGER NOT NULL REFERENCES group_bets(id),
    user_id       INTEGER NOT NULL REFERENCES users(id),
    joined_at     TEXT    NOT NULL,
    PRIMARY KEY (group_bet_id, user_id)
);

-- The ledger. One row per money movement. Balance = SUM(amount_cents).
CREATE TABLE IF NOT EXISTS transactions (
    id            INTEGER PRIMARY KEY,
    user_id       INTEGER NOT NULL REFERENCES users(id),
    type          TEXT    NOT NULL CHECK (type IN ({", ".join(f"'{t}'" for t in TX_TYPES)})),
    amount_cents  INTEGER NOT NULL CHECK (amount_cents <> 0),
    bet_id        INTEGER REFERENCES bets(id),
    group_bet_id  INTEGER REFERENCES group_bets(id),
    note          TEXT,
    created_at    TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_transactions_user ON transactions(user_id);

-- Ledger rows are permanent: the database refuses to edit or delete them.
-- A mistake is fixed by adding a new correcting row, never by changing history.
CREATE TRIGGER IF NOT EXISTS ledger_no_update BEFORE UPDATE ON transactions
BEGIN SELECT RAISE(ABORT, 'ledger rows are permanent and cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS ledger_no_delete BEFORE DELETE ON transactions
BEGIN SELECT RAISE(ABORT, 'ledger rows are permanent and cannot be deleted'); END;

-- Real games, odds and scores from the sports data feed (see odds_feed.py).
-- Two feeds fill this table: ESPN (espn_feed.py: live scores, status, odds) and The Odds
-- API (odds_feed.py: odds + the event id needed for player odds). Real games only.
CREATE TABLE IF NOT EXISTS games (
    id                TEXT    PRIMARY KEY,        -- the feed's event id, e.g. "e912304de2b2ce35b473ce2ecd3d1502"
    sport_key         TEXT    NOT NULL,           -- the feed's sport, e.g. "basketball_nba"
    league            TEXT    NOT NULL,           -- what the app shows, e.g. "NBA"
    home_team         TEXT    NOT NULL,
    away_team         TEXT    NOT NULL,
    commence_time     TEXT    NOT NULL,           -- start time, ISO 8601 UTC
    home_odds         INTEGER,                    -- American odds, e.g. -140 (NULL = no odds yet)
    away_odds         INTEGER,
    bookmaker         TEXT,                       -- which sportsbook the odds came from
    odds_updated_at   TEXT,
    completed         INTEGER NOT NULL DEFAULT 0, -- 1 once the game is final
    home_score        INTEGER,
    away_score        INTEGER,
    scores_updated_at TEXT,
    source            TEXT    NOT NULL DEFAULT 'live' CHECK (source IN ('live', 'sample')), -- always 'live' now
    espn_id           TEXT,                       -- ESPN's event id
    home_team_id      TEXT,                       -- ESPN's team ids, for rosters
    away_team_id      TEXT,
    state             TEXT,                       -- 'pre', 'in' (being played) or 'post'
    status_detail     TEXT,                       -- e.g. "9:53 - 4th"
    odds_event_id     TEXT                        -- The Odds API's event id, for player odds
);
CREATE INDEX IF NOT EXISTS idx_games_league ON games(league, commence_time);

-- The exact picks in a bet or group bet, so it can settle itself (see settlement.py).
CREATE TABLE IF NOT EXISTS bet_legs (
    id                INTEGER PRIMARY KEY,
    bet_id            INTEGER REFERENCES bets(id),        -- one of these two is set
    group_bet_id      INTEGER REFERENCES group_bets(id),
    game_id           TEXT    NOT NULL,
    market            TEXT    NOT NULL CHECK (market IN ('moneyline', 'prop')),
    side              TEXT    NOT NULL,                   -- home, away, over or under
    odds              REAL    NOT NULL,                   -- decimal, when the bet was placed
    result            TEXT    CHECK (result IN ('won', 'lost', 'push')),  -- NULL until the game is final
    CHECK ((bet_id IS NULL) <> (group_bet_id IS NULL))
);
CREATE INDEX IF NOT EXISTS idx_bet_legs_game ON bet_legs(game_id, result);
CREATE INDEX IF NOT EXISTS idx_bet_legs_bet ON bet_legs(bet_id);
CREATE INDEX IF NOT EXISTS idx_bet_legs_group ON bet_legs(group_bet_id);

-- Votes in "Who wins?" (routers/polls.py). One per person per game.
CREATE TABLE IF NOT EXISTS poll_votes (
    game_id           TEXT    NOT NULL,
    user_id           INTEGER NOT NULL REFERENCES users(id),
    side              TEXT    NOT NULL CHECK (side IN ('home', 'away')),
    voted_at          TEXT    NOT NULL,
    PRIMARY KEY (game_id, user_id)
);

-- Real stats, one row per player per game played and per team per game (see stats.py).
-- Replaced on every download, so never add anything else here.
CREATE TABLE IF NOT EXISTS player_games (
    sport_key TEXT NOT NULL, player_id TEXT NOT NULL, name TEXT NOT NULL, name_key TEXT NOT NULL,
    position TEXT, team_key TEXT NOT NULL, opponent TEXT NOT NULL, date TEXT NOT NULL,
    points REAL, rebounds REAL, assists REAL, passing_yards REAL, rushing_yards REAL, receiving_yards REAL
);
CREATE INDEX IF NOT EXISTS idx_player_games_player ON player_games(sport_key, player_id, date);
CREATE INDEX IF NOT EXISTS idx_player_games_name ON player_games(sport_key, name_key);
CREATE INDEX IF NOT EXISTS idx_player_games_team ON player_games(sport_key, team_key, date);
CREATE TABLE IF NOT EXISTS team_games (
    sport_key TEXT NOT NULL, date TEXT NOT NULL, team_key TEXT NOT NULL, opponent TEXT NOT NULL,
    home INTEGER NOT NULL, points_for INTEGER NOT NULL, points_against INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_team_games_team ON team_games(sport_key, team_key, date);
CREATE TABLE IF NOT EXISTS stats_loads (
    sport_key TEXT PRIMARY KEY, loaded_at TEXT NOT NULL, through TEXT NOT NULL  -- date of the newest game
);

-- One row per call to the feed, so we can cache (and see how many credits are left).
CREATE TABLE IF NOT EXISTS feed_runs (
    id                INTEGER PRIMARY KEY,
    sport_key         TEXT    NOT NULL,
    kind              TEXT    NOT NULL CHECK (kind IN ('odds', 'scores')),
    fetched_at        TEXT    NOT NULL,
    ok                INTEGER NOT NULL,           -- 1 = success, 0 = the call failed
    games_saved       INTEGER NOT NULL DEFAULT 0,
    credits_remaining INTEGER,                    -- from the feed's response headers, when sent
    error             TEXT,
    credits           INTEGER NOT NULL DEFAULT 1  -- 2 for scores calls that include final scores
);
CREATE INDEX IF NOT EXISTS idx_feed_runs_lookup ON feed_runs(sport_key, kind, fetched_at);

-- Player odds we've fetched. The newest row per game is the cache; adding up today's
-- credits is how the daily limit works (see props_for in odds_feed.py).
CREATE TABLE IF NOT EXISTS prop_calls (
    id                INTEGER PRIMARY KEY,
    game_id           TEXT    NOT NULL,
    fetched_at        TEXT    NOT NULL,
    credits           INTEGER NOT NULL,
    props             TEXT    NOT NULL            -- JSON list
);
CREATE INDEX IF NOT EXISTS idx_prop_calls_game ON prop_calls(game_id, id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def utc_stamp(stamp) -> str | None:
    """'2026-11-04T00:10:00Z' -> '2026-11-04T00:10:00+00:00', the one format we save."""
    try:
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")


def team_key(name: str) -> str:
    """The feeds spell some teams differently, e.g. 'LA Clippers' / 'Los Angeles Clippers'."""
    return "".join(c for c in name.lower().replace("los angeles", "la") if c.isalnum())


def find_game(conn, sport_key: str, home: str, away: str, start: str) -> str | None:
    """Finds a game another feed already saved: same teams, starting within 12 hours."""
    begins = datetime.fromisoformat(start)
    for row in conn.execute(
        "SELECT id, home_team, away_team FROM games WHERE sport_key = ? AND commence_time BETWEEN ? AND ?",
        (sport_key, (begins - timedelta(hours=12)).isoformat(timespec="seconds"),
         (begins + timedelta(hours=12)).isoformat(timespec="seconds")),
    ):
        if (team_key(row["home_team"]), team_key(row["away_team"])) == (team_key(home), team_key(away)):
            return row["id"]
    return None


def to_cents(dollars: float) -> int:
    return round(dollars * 100)


def to_dollars(cents: int) -> float:
    return cents / 100


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)  # we manage transactions
    conn.row_factory = sqlite3.Row  # rows act like dicts: row["username"]
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def reading():
    """For endpoints that only read. Usage:  with db.reading() as conn: ..."""
    conn = _connect()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def writing():
    """
    For endpoints that change anything. Everything inside the `with` block
    happens all-or-nothing: if any step raises an error, nothing is saved.

    BEGIN IMMEDIATE locks the database for writing, so two requests can't both
    check a balance and both spend the same money at the same moment.
    """
    conn = _connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


# ---------- Ledger helpers ----------

def record(conn, user_id: int, tx_type: str, amount_cents: int,
           bet_id: int | None = None, group_bet_id: int | None = None,
           note: str | None = None) -> int:
    """Adds one row to the ledger. Returns the new transaction id."""
    if tx_type not in TX_TYPES:
        raise ValueError(f"unknown transaction type: {tx_type}")
    cur = conn.execute(
        "INSERT INTO transactions (user_id, type, amount_cents, bet_id, group_bet_id, note, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, tx_type, amount_cents, bet_id, group_bet_id, note, now()),
    )
    return cur.lastrowid


def balance_cents(conn, user_id: int) -> int:
    """A user's balance is simply the sum of their ledger rows."""
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM transactions WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    return row["total"]


def create_user(conn, username: str, display_name: str, password_hash: str | None = None) -> int:
    """New user + their fake starting money, recorded in the ledger."""
    cur = conn.execute(
        "INSERT INTO users (username, display_name, created_at, password_hash) VALUES (?, ?, ?, ?)",
        (username, display_name, now(), password_hash),
    )
    user_id = cur.lastrowid
    record(conn, user_id, "signup_bonus", STARTING_BALANCE_CENTS, note="Fake starting balance")
    return user_id


# ---------- Setup ----------

# The three test users (joseph, shamar, navian) log in with this password.
# Turn test users off on the real server with SEED_TEST_USERS=false (see SETUP.md).
TEST_PASSWORD = "nsjwager123"


def seed_test_users() -> bool:
    return os.environ.get("SEED_TEST_USERS", "true").strip().lower() not in ("false", "0", "no")


def init_db() -> None:
    """Creates the tables (if needed) and adds test data to an empty database."""
    conn = _connect()
    try:
        conn.executescript(SCHEMA)
        # Databases made before log-in existed: add the password column.
        columns = [r["name"] for r in conn.execute("PRAGMA table_info(users)")]
        if "password_hash" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
        if "age_confirmed_at" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN age_confirmed_at TEXT")
        # Databases made before live scores and players existed.
        columns = [r["name"] for r in conn.execute("PRAGMA table_info(games)")]
        for name in ("espn_id", "home_team_id", "away_team_id", "state", "status_detail", "odds_event_id"):
            if name not in columns:
                conn.execute(f"ALTER TABLE games ADD COLUMN {name} TEXT")
        # Databases made before bets settled themselves.
        for table, name, kind in (("bets", "refunded", "INTEGER NOT NULL DEFAULT 0"),
                                  ("group_bets", "refunded", "INTEGER NOT NULL DEFAULT 0"),
                                  ("feed_runs", "credits", "INTEGER NOT NULL DEFAULT 1")):
            if name not in [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_games_espn ON games(espn_id)")
    finally:
        conn.close()

    with writing() as conn:
        if seed_test_users():
            if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
                _seed(conn)
            _give_test_users_a_password(conn)
        # Older versions saved made-up games. Clear them out of existing databases.
        conn.execute("DELETE FROM games WHERE source = 'sample'")


def _give_test_users_a_password(conn) -> None:
    """Test users from before log-in existed get TEST_PASSWORD, so they can still log in."""
    from auth import hash_password

    conn.execute("UPDATE users SET age_confirmed_at = ? WHERE age_confirmed_at IS NULL"
                 " AND username IN ('joseph', 'shamar', 'navian')", (now(),))

    for row in conn.execute(
        "SELECT id FROM users WHERE password_hash IS NULL AND username IN ('joseph', 'shamar', 'navian')"
    ).fetchall():
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(TEST_PASSWORD), row["id"]))


def _seed(conn) -> None:
    """Three test accounts with the starting balance. No made-up bets or games."""
    for username in ("joseph", "shamar", "navian"):
        create_user(conn, username, username.capitalize())
