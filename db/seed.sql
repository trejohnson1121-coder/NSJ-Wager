-- Sample data for testing. Run after schema.sql:  psql -d nsj_wager -f seed.sql

INSERT INTO users (username, email, password_hash) VALUES
  ('joseph', 'joseph@example.com', 'hash'),
  ('shamar', 'shamar@example.com', 'hash'),
  ('navian', 'navian@example.com', 'hash');

INSERT INTO friends (user_id, friend_id, status) VALUES
  (1, 2, 'accepted'), (1, 3, 'accepted'), (2, 3, 'accepted');

-- No made-up games, odds or bets: real games come from the backend's feeds.
