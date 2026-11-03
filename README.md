# NSJ Wager — Database

## Setup (Mac)

```bash
brew install postgresql@16
brew services start postgresql@16
createdb nsj_wager
psql -d nsj_wager -f schema.sql
psql -d nsj_wager -f seed.sql   # optional sample data
```

Python connection: `postgresql://localhost/nsj_wager`

## Tables

| Table | Holds |
|---|---|
| `users` | Accounts and fake-money balance |
| `friends` | Friend requests |
| `games` | Upcoming and finished games |
| `odds` | The picks for each game and their odds |
| `bets` | Bets users place |
| `bet_picks` | The picks inside each bet (2+ = parlay) |
| `group_bets` | Friend bets: `pool` or `versus` |
| `group_bet_members` | Who joined a friend bet and their pick |

## Two rules

1. Money is in cents: `$20.00` = `2000`.
2. When placing a bet, insert the bet and subtract the balance in the same transaction.
