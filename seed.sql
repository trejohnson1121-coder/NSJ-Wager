-- Sample data for testing. Run after schema.sql:  psql -d nsj_wager -f seed.sql

INSERT INTO users (username, email, password_hash) VALUES
  ('joseph', 'joseph@example.com', 'hash'),
  ('shamar', 'shamar@example.com', 'hash'),
  ('navian', 'navian@example.com', 'hash');

INSERT INTO friends (user_id, friend_id, status) VALUES
  (1, 2, 'accepted'), (1, 3, 'accepted'), (2, 3, 'accepted');

INSERT INTO games (sport, home_team, away_team, start_time) VALUES
  ('NBA', 'Charlotte Hornets', 'Boston Celtics',  now() + interval '1 day'),
  ('NFL', 'Carolina Panthers', 'Atlanta Falcons', now() + interval '4 days');

INSERT INTO odds (game_id, bet_type, pick, odds) VALUES
  (1, 'moneyline', 'Hornets',      230),   -- 1
  (1, 'moneyline', 'Celtics',     -280),   -- 2
  (1, 'spread',    'Hornets +6.5', -110),  -- 3
  (1, 'total',     'Over 221.5',   -110),  -- 4
  (2, 'moneyline', 'Panthers',     120),   -- 5
  (2, 'moneyline', 'Falcons',     -140);   -- 6

-- Joseph bets $20 on a 2-pick parlay
INSERT INTO bets (user_id, stake_cents, payout_cents) VALUES (1, 2000, 7288);
INSERT INTO bet_picks (bet_id, odds_id, odds) VALUES (1, 3, -110), (1, 4, -110);
UPDATE users SET balance_cents = balance_cents - 2000 WHERE id = 1;

-- Shamar vs Navian, $25 each on the NFL game
INSERT INTO group_bets (creator_id, game_id, type, buy_in_cents) VALUES (2, 2, 'versus', 2500);
INSERT INTO group_bet_members (group_bet_id, user_id, odds_id, accepted) VALUES
  (1, 2, 5, TRUE), (1, 3, 6, TRUE);
