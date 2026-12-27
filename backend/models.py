"""
Data shapes shared by the whole team.
Change these in a pull request so the frontend knows what changed.
"""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

BetStatus = Literal["pending", "won", "lost", "push"]  # push = tie, stake returned


# ---------- Users ----------
class UserCreate(BaseModel):
    username: str
    display_name: str


class User(UserCreate):
    id: int
    balance: float = 100.0  # fake starting balance for testing
    age_confirmed: bool = Field(False, description="Has passed the 21+ check")


class PublicUser(UserCreate):
    """What other people can see about someone."""
    id: int


# ---------- Accounts (auth.py, routers/auth.py) ----------
class SignUp(BaseModel):
    username: str = Field(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9_]+$",
                          examples=["joseph"], description="Letters, numbers and _ only")
    display_name: str = Field(min_length=1, max_length=40, examples=["Joseph"])
    password: str = Field(min_length=8, max_length=128)
    birth_date: date = Field(description="Checked for 21+, then thrown away. Never saved.")


class ConfirmAge(BaseModel):
    birth_date: date


class DeleteAccount(BaseModel):
    password: str


class LogIn(BaseModel):
    username: str
    password: str


class Session(BaseModel):
    """What sign-up and log-in send back. The app sends `token` as `Authorization: Bearer <token>`."""
    token: str
    user: User


# ---------- Bets ----------
class Pick(BaseModel):
    """Exactly what was picked, so the server can check the odds and settle it."""
    game_id: str
    market: Literal["moneyline", "prop"] = "moneyline"
    side: Literal["home", "away", "over", "under"]
    prop_id: str | None = Field(None, description="For player picks: the id from GET /games/{id}/props")


class BetCreate(BaseModel):
    """What the app sends when someone places a bet."""
    user_id: int
    game: str = Field(examples=["Panthers vs Falcons"])
    sport: str = Field(examples=["NFL"])
    pick: str = Field(examples=["Panthers"])
    amount: float = Field(gt=0)
    odds: float = Field(gt=1, examples=[2.1])
    picks: list[Pick] = Field([], max_length=12, description="Without these, only an admin can settle the bet")


class Bet(BaseModel):
    """What the API sends back."""
    id: int
    user_id: int
    game: str
    sport: str
    pick: str
    amount: float
    odds: float
    status: BetStatus = "pending"


# ---------- Group bets ----------
class GroupBetCreate(BaseModel):
    name: str = Field(examples=["Sunday squad"])
    creator_id: int
    game: str
    sport: str
    pick: str
    odds: float = Field(gt=1)
    buy_in: float = Field(gt=0, description="Amount each member puts in")
    picks: list[Pick] = Field([], max_length=1)


class GroupBet(BaseModel):
    id: int
    name: str
    creator_id: int
    game: str
    sport: str
    pick: str
    odds: float
    buy_in: float
    members: list[int] = []
    total_amount: float = 0
    status: BetStatus = "pending"


class JoinGroupBet(BaseModel):
    user_id: int


class SettleBet(BaseModel):
    status: Literal["won", "lost"]


# ---------- Wallet / ledger ----------
TransactionType = Literal[
    "signup_bonus", "deposit", "withdrawal",
    "bet_stake", "bet_payout", "group_buy_in", "group_payout",
]


class MoneyRequest(BaseModel):
    """Body for a simulated deposit or withdrawal."""
    amount: float = Field(gt=0, le=10_000, examples=[25])


class Transaction(BaseModel):
    """One row of the ledger. amount is negative when money leaves the balance."""
    id: int
    user_id: int
    type: TransactionType
    amount: float
    bet_id: int | None = None
    group_bet_id: int | None = None
    note: str | None = None
    created_at: str


# ---------- Games (real data only: espn_feed.py and odds_feed.py) ----------
class Game(BaseModel):
    """A game you can bet on. Odds are American (e.g. -140, +120), like the app shows."""
    id: str
    league: str = Field(examples=["NBA"])
    sport_key: str = Field(examples=["basketball_nba"])
    home_team: str
    away_team: str
    commence_time: str = Field(description="Start time, ISO 8601 UTC")
    home_odds: int | None = None
    away_odds: int | None = None
    bookmaker: str | None = None
    odds_updated_at: str | None = None
    completed: bool = False
    home_score: int | None = None
    away_score: int | None = None
    source: Literal["live"] = "live"
    state: Literal["pre", "in", "post"] = Field("pre", description="'in' = being played right now")
    status_detail: str | None = Field(None, examples=["9:53 - 4th"])
    scores_updated_at: str | None = None


class Player(BaseModel):
    id: str
    name: str
    position: str | None = None
    jersey: str | None = None
    headshot: str | None = Field(None, description="Photo address")
    injury: str | None = Field(None, examples=["Out"])
    stats: str | None = Field(None, description="Stats in this game, once it starts",
                              examples=["24 PTS, 12 REB, 6 AST, 32 MIN"])


class TeamPlayers(BaseModel):
    side: Literal["home", "away"]
    team: str
    players: list[Player]


class PastValue(BaseModel):
    date: str
    opponent: str
    value: float


class PropTrend(BaseModel):
    """How this player has done on this stat lately (stats.py)."""
    last5: list[PastValue] = Field(description="Newest first")
    last5_avg: float
    season_avg: float
    games_played: int
    last5_over: int = Field(description="How many of the last five beat the line")
    projection: float | None = None
    lean: Literal["over", "under", "even"] | None = Field(None, description="None = under 5 games played")


class PlayerProp(BaseModel):
    """A real sportsbook over/under on one player. Odds are American."""
    id: str
    player: str
    stat: str = Field(examples=["Points"])
    line: float
    over_odds: int
    under_odds: int
    bookmaker: str
    trend: PropTrend | None = None


class PlayerProps(BaseModel):
    props: list[PlayerProp]
    message: str | None = Field(None, description="Why the list is empty")


# ---------- Polls ----------
class Vote(BaseModel):
    side: Literal["home", "away"]


class Poll(BaseModel):
    game_id: str
    home: int
    away: int
    mine: Literal["home", "away"] | None = None


# ---------- Team form and predictions (stats.py) ----------
class PastGame(BaseModel):
    result: Literal["W", "L", "T"]
    score: str = Field(examples=["114-102"])
    home: bool
    opponent: str
    date: str


class TeamForm(BaseModel):
    side: Literal["home", "away"]
    team: str
    record: str = Field(examples=["18-11"])
    last5: list[PastGame]
    last5_scored: float
    last5_allowed: float


class Prediction(BaseModel):
    """Chances of winning, in percent. An estimate from past results, not a promise."""
    home: int
    away: int
    margin: float
    odds_home: int | None = Field(None, description="The home team's chance according to the odds")


class Insights(BaseModel):
    teams: list[TeamForm]
    prediction: Prediction | None = None
    through: str | None = Field(None, description="Date of the newest game in the stats")
