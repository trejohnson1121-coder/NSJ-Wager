"""
Turning picks into bets, and paying them out when the game is final.

Each pick ("leg") is saved in bet_legs with the exact game it's on. When a game is
final, settle_finished() grades its legs and settles every bet that's fully decided:
    any leg lost            -> the bet is lost
    every leg won           -> paid stake x odds
    a tie (NFL)             -> that leg is a "push": it drops out of a parlay, and a
                               single bet gets its stake back
Player picks need player stats, which the odds feed doesn't have, so a bet waiting on
one stays pending until an admin settles it (it still loses if another leg loses).
Bets placed before this existed have no legs, so they're also settled by an admin.
"""
import json
import logging
import threading

from fastapi import HTTPException

import database as db
import espn_feed
import odds_feed

log = logging.getLogger("nsj.settlement")
CHECK_EVERY_SECONDS = 5 * 60


def to_decimal(american: int) -> float:
    return 1 + american / 100 if american > 0 else 1 + 100 / abs(american)


# ---------- Placing: check picks against the saved games ----------

def _leg(conn, pick) -> dict:
    """Looks up the real game, label and price. Never trusts the ones the app sent."""
    game = conn.execute("SELECT * FROM games WHERE id = ?", (pick.game_id,)).fetchone()
    if not game:
        raise HTTPException(404, "That game is no longer available")
    name = f"{game['away_team']} vs. {game['home_team']}"
    if game["commence_time"] <= db.now() or game["completed"] or (game["state"] or "pre") != "pre":
        raise HTTPException(400, f"Betting is closed: {name} has started")

    if pick.market == "moneyline":
        if pick.side not in ("home", "away"):
            raise HTTPException(422, "Pick home or away")
        label, price, market_id = game[f"{pick.side}_team"], game[f"{pick.side}_odds"], ""
    else:
        if pick.side not in ("over", "under"):
            raise HTTPException(422, "Pick over or under")
        saved = conn.execute(
            "SELECT props FROM prop_calls WHERE game_id = ? ORDER BY id DESC LIMIT 1", (game["id"],)
        ).fetchone()
        prop = next((p for p in json.loads(saved["props"]) if p["id"] == pick.prop_id), None) if saved else None
        if not prop:
            raise HTTPException(409, "That player line is no longer available. Remove it and pick again.")
        label = f"{prop['player']} {pick.side.capitalize()} {prop['line']} {prop['stat']}"
        price, market_id = prop[f"{pick.side}_odds"], prop["id"]
    if price is None:
        raise HTTPException(409, f"There are no odds for {name} right now")
    return {"game_id": game["id"], "market": pick.market, "market_id": market_id, "side": pick.side,
            "label": label, "game": name, "sport": game["league"], "odds": to_decimal(price)}


def check_picks(conn, picks, shown_odds: float) -> dict:
    """The bet's real text, odds and legs. Refuses if the odds moved since the app showed them."""
    legs = [_leg(conn, p) for p in picks]
    if len({(leg["game_id"], leg["market"], leg["market_id"]) for leg in legs}) != len(legs):
        raise HTTPException(400, "Only one pick per game or player line")
    odds = 1.0
    for leg in legs:
        odds *= leg["odds"]
    if abs(odds - shown_odds) > odds * 0.001:
        raise HTTPException(409, "The odds just changed. Check your picks and try again.")
    return {
        "game": " | ".join(leg["game"] for leg in legs), "pick": " + ".join(leg["label"] for leg in legs),
        "sport": ", ".join(dict.fromkeys(leg["sport"] for leg in legs)), "odds": round(odds, 4), "legs": legs,
    }


def save_legs(conn, legs: list[dict], bet_id: int | None = None, group_bet_id: int | None = None) -> None:
    for leg in legs:
        conn.execute(
            "INSERT INTO bet_legs (bet_id, group_bet_id, game_id, market, side, odds) VALUES (?, ?, ?, ?, ?, ?)",
            (bet_id, group_bet_id, leg["game_id"], leg["market"], leg["side"], leg["odds"]),
        )


def group_is_closed(conn, group_id: int) -> bool:
    """True once a group bet's game has started, so nobody can join knowing the score."""
    return conn.execute(
        "SELECT 1 FROM bet_legs l JOIN games g ON g.id = l.game_id WHERE l.group_bet_id = ?"
        " AND (g.commence_time <= ? OR g.completed = 1 OR COALESCE(g.state, 'pre') != 'pre')",
        (group_id, db.now()),
    ).fetchone() is not None


# ---------- Paying out (used by the admin buttons too) ----------

def pay_bet(conn, bet, status: str, refund_reason: str = "tie") -> None:
    """status: 'won', 'lost' or 'push' (stake back). The caller checks it's still pending."""
    _mark(conn, "bets", bet["id"], status)
    if status == "won":
        db.record(conn, bet["user_id"], "bet_payout", round(bet["amount_cents"] * bet["odds"]),
                  bet_id=bet["id"], note=bet["pick"])
    elif status == "push":
        db.record(conn, bet["user_id"], "bet_payout", bet["amount_cents"], bet_id=bet["id"],
                  note=f"Refund ({refund_reason}): {bet['pick']}")


def pay_group(conn, group, status: str, refund_reason: str = "tie") -> None:
    _mark(conn, "group_bets", group["id"], status)
    if status == "lost":
        return
    share = group["buy_in_cents"] if status == "push" else round(group["buy_in_cents"] * group["odds"])
    note = f"Refund ({refund_reason}): {group['name']}" if status == "push" else group["name"]
    for member in conn.execute(
        "SELECT user_id FROM group_bet_members WHERE group_bet_id = ?", (group["id"],)
    ).fetchall():
        db.record(conn, member["user_id"], "group_payout", share, group_bet_id=group["id"], note=note)


def _mark(conn, table: str, row_id: int, status: str) -> None:
    # Existing databases only allow pending/won/lost, so a push is saved as won + refunded.
    conn.execute(
        f"UPDATE {table} SET status = ?, refunded = ?, settled_at = ? WHERE id = ?",
        ("won" if status == "push" else status, 1 if status == "push" else 0, db.now(), row_id),
    )


def shown_status(row) -> str:
    return "push" if row["refunded"] else row["status"]


# ---------- Settling finished games ----------

FINAL_LEGS = (
    "FROM bet_legs l JOIN games g ON g.id = l.game_id WHERE l.result IS NULL AND l.market = 'moneyline'"
    " AND g.completed = 1 AND g.home_score IS NOT NULL AND g.away_score IS NOT NULL"
)


def settle_finished() -> int:
    """Grades legs on final games and pays decided bets. Safe to call any time. Returns bets settled."""
    with db.reading() as conn:
        if not conn.execute(f"SELECT 1 {FINAL_LEGS} LIMIT 1").fetchone():
            return 0
    settled = 0
    with db.writing() as conn:  # all or nothing, and only one settler at a time
        for leg in conn.execute(f"SELECT l.*, g.home_score, g.away_score {FINAL_LEGS}").fetchall():
            margin = leg["home_score"] - leg["away_score"]
            if leg["side"] == "away":
                margin = -margin
            result = "push" if margin == 0 else "won" if margin > 0 else "lost"
            conn.execute("UPDATE bet_legs SET result = ? WHERE id = ?", (result, leg["id"]))
            table, column, pay = ("bets", "bet_id", pay_bet) if leg["bet_id"] else ("group_bets", "group_bet_id", pay_group)
            settled += _settle_if_decided(conn, table, column, leg[column], pay)
    return settled


def _settle_if_decided(conn, table: str, column: str, row_id: int, pay) -> int:
    bet = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
    if bet["status"] != "pending":
        return 0  # an admin already settled it
    legs = conn.execute(f"SELECT odds, result FROM bet_legs WHERE {column} = ?", (row_id,)).fetchall()
    results = [leg["result"] for leg in legs]
    if "lost" in results:
        pay(conn, bet, "lost")
        return 1
    if None in results:
        return 0
    if "won" not in results:
        pay(conn, bet, "push")
        return 1
    if "push" in results:  # a tied leg drops out, so the parlay pays the odds of the rest
        odds = 1.0
        for leg in legs:
            odds *= leg["odds"] if leg["result"] == "won" else 1
        conn.execute(f"UPDATE {table} SET odds = ? WHERE id = ?", (round(odds, 4), row_id))
        bet = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
    pay(conn, bet, "won")
    return 1


# ---------- Refunding bets on the old made-up games ----------

# The app used to list these made-up games. They were never played, so bets on them can't
# be won or lost. Real teams do meet, so a bet must also be from before real games went live.
SAMPLE_GAMES = {
    "Boston Celtics vs. Los Angeles Lakers", "Miami Heat vs. Golden State Warriors",
    "Philadelphia Eagles vs. Dallas Cowboys", "Buffalo Bills vs. Kansas City Chiefs",
    "Boston Red Sox vs. New York Yankees", "Arsenal vs. Manchester City", "Panthers vs Falcons",
    "LeBron James Points", "Jayson Tatum Points", "Stephen Curry Three Pointers Made",
    "Dak Prescott Passing Yards",
}
REAL_GAMES_SINCE = "2026-12-27T01:20:00+00:00"


def refund_sample_bets() -> int:
    """Returns the stake on pending bets that include a made-up game. Runs at startup; once refunded, it's done."""
    refunded = 0
    with db.writing() as conn:
        for table, column, pay in (("bets", "bet_id", pay_bet), ("group_bets", "group_bet_id", pay_group)):
            for bet in conn.execute(
                f"SELECT * FROM {table} WHERE status = 'pending' AND created_at < ?"
                f" AND id NOT IN (SELECT {column} FROM bet_legs WHERE {column} IS NOT NULL)", (REAL_GAMES_SINCE,)
            ).fetchall():
                if SAMPLE_GAMES.intersection(bet["game"].split(" | ")):
                    pay(conn, bet, "push", refund_reason="sample game")
                    refunded += 1
    if refunded:
        log.info("Refunded %s bet(s) on made-up games", refunded)
    return refunded


# ---------- Running by itself ----------

def check_once() -> int:
    """Gets final scores if any bet is waiting on one, then settles."""
    if odds_feed.sports_awaiting_finals(likely_over=False):
        espn_feed.refresh()
        odds_feed.refresh_finals()
    return settle_finished()


def start() -> threading.Event:
    """Checks every few minutes, so bets settle even when nobody has the app open."""
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            try:
                count = check_once()
                if count:
                    log.info("Settled %s bet(s)", count)
            except Exception:
                log.exception("Settling failed; will try again")
            stop.wait(CHECK_EVERY_SECONDS)

    threading.Thread(target=loop, name="settlement", daemon=True).start()
    return stop
