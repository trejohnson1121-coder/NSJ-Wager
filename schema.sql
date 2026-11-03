-- NSJ Wager — simple PostgreSQL schema
-- Money is stored in cents ($20.00 = 2000).
-- Run:  psql -d nsj_wager -f schema.sql

-- People using the app
CREATE TABLE users (
    id            SERIAL PRIMARY KEY,
    username      TEXT UNIQUE NOT NULL,
    email         TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    balance_cents INT  NOT NULL DEFAULT 100000 CHECK (balance_cents >= 0),  -- starts with $1,000 fake money
    created_at    TIMESTAMP DEFAULT now()
);

-- Who is friends with who
CREATE TABLE friends (
    user_id   INT REFERENCES users(id),
    friend_id INT REFERENCES users(id),
    status    TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'accepted')),
    PRIMARY KEY (user_id, friend_id)
);

-- Games you can bet on (filled from the odds API)
CREATE TABLE games (
    id         SERIAL PRIMARY KEY,
    sport      TEXT NOT NULL,          -- 'NBA', 'NFL', ...
    home_team  TEXT NOT NULL,
    away_team  TEXT NOT NULL,
    start_time TIMESTAMP NOT NULL,
    status     TEXT DEFAULT 'upcoming' CHECK (status IN ('upcoming', 'live', 'final')),
    home_score INT,
    away_score INT
);

-- The choices for each game and their odds
CREATE TABLE odds (
    id        SERIAL PRIMARY KEY,
    game_id   INT REFERENCES games(id),
    bet_type  TEXT NOT NULL CHECK (bet_type IN ('moneyline', 'spread', 'total')),
    pick      TEXT NOT NULL,           -- 'Hornets', 'Celtics -6.5', 'Over 221.5'
    odds      INT  NOT NULL,           -- American odds: -110, +230
    result    TEXT DEFAULT 'pending' CHECK (result IN ('pending', 'won', 'lost', 'push'))
);

-- A bet a user places (single = 1 pick, parlay = 2+ picks)
CREATE TABLE bets (
    id             SERIAL PRIMARY KEY,
    user_id        INT REFERENCES users(id),
    stake_cents    INT NOT NULL CHECK (stake_cents > 0),
    payout_cents   INT NOT NULL,       -- what they win if it hits
    status         TEXT DEFAULT 'open' CHECK (status IN ('open', 'won', 'lost', 'push')),
    placed_at      TIMESTAMP DEFAULT now()
);

-- The picks inside a bet
CREATE TABLE bet_picks (
    bet_id  INT REFERENCES bets(id),
    odds_id INT REFERENCES odds(id),
    odds    INT NOT NULL,              -- odds copied at the time the bet was placed
    PRIMARY KEY (bet_id, odds_id)
);

-- Friend bets: 'pool' = chip in together, 'versus' = bet against each other
CREATE TABLE group_bets (
    id          SERIAL PRIMARY KEY,
    creator_id  INT REFERENCES users(id),
    game_id     INT REFERENCES games(id),
    type        TEXT NOT NULL CHECK (type IN ('pool', 'versus')),
    buy_in_cents INT NOT NULL CHECK (buy_in_cents > 0),
    status      TEXT DEFAULT 'open' CHECK (status IN ('open', 'locked', 'settled'))
);

-- Who is in each friend bet and which side they picked
CREATE TABLE group_bet_members (
    group_bet_id INT REFERENCES group_bets(id),
    user_id      INT REFERENCES users(id),
    odds_id      INT REFERENCES odds(id),   -- their pick
    accepted     BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (group_bet_id, user_id)
);
