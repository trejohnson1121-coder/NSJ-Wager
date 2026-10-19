"""
Temporary in-memory "database".

Everything here resets when the server restarts. That's fine for now so the
frontend has something to talk to. Later, swap this for a real database
(SQLite/PostgreSQL) without changing the routes much.
"""
from models import Bet, GroupBet, User

users: dict[int, User] = {
    1: User(id=1, username="joseph", display_name="Joseph"),
    2: User(id=2, username="shamar", display_name="Shamar"),
    3: User(id=3, username="navian", display_name="Navian"),
}

bets: dict[int, Bet] = {
    1: Bet(id=1, user_id=1, game="Panthers vs Falcons", sport="NFL",
           pick="Panthers", amount=10, odds=2.1),
}

group_bets: dict[int, GroupBet] = {
    1: GroupBet(id=1, name="Sunday squad", creator_id=1, game="Panthers vs Falcons",
                sport="NFL", pick="Panthers", odds=2.1, buy_in=10,
                members=[1, 2, 3], total_amount=30),
}


def next_id(table: dict) -> int:
    return max(table.keys(), default=0) + 1
