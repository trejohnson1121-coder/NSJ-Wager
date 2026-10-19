import type { Bet } from "../api";
import { decimalToAmerican, formatAmerican } from "../odds";

type MyBetsProps = {
  bets: Bet[];
  onSettle: (betId: number, status: "won" | "lost") => void;
};

function MyBets({ bets, onSettle }: MyBetsProps) {
  return (
    <main className="my-bets">
      <h2>My Bets</h2>

      {bets.length === 0 ? (
        <div className="no-games">
          <h3>No bets yet</h3>
          <p>Head to Sports to build your first bet slip.</p>
        </div>
      ) : (
        <div className="bet-history">
          {[...bets].reverse().map((bet) => {
            // Parlays are saved as one bet with picks joined by " + ".
            const legs = bet.pick.split(" + ").length;

            return (
              <div className="bet-card" key={bet.id}>
                <div className="bet-card-header">
                  <span className="bet-type">
                    {legs > 1 ? `${legs}-Leg Parlay` : "Single"} · {bet.sport}
                  </span>
                  <span className={`bet-status status-${bet.status}`}>
                    {bet.status}
                  </span>
                </div>

                <h3>{bet.pick}</h3>
                <p className="bet-game">{bet.game}</p>

                <div className="bet-card-stats">
                  <div>
                    <span>Odds</span>
                    <strong>{formatAmerican(decimalToAmerican(bet.odds))}</strong>
                  </div>
                  <div>
                    <span>Stake</span>
                    <strong>${bet.amount.toFixed(2)}</strong>
                  </div>
                  <div>
                    <span>{bet.status === "pending" ? "To Win" : "Paid"}</span>
                    <strong>
                      $
                      {bet.status === "lost"
                        ? "0.00"
                        : (bet.amount * bet.odds).toFixed(2)}
                    </strong>
                  </div>
                </div>

                {/* There are no real game results yet, so these let you
                    test what happens when a bet wins or loses. */}
                {bet.status === "pending" && (
                  <div className="settle-buttons">
                    <span>Demo:</span>
                    <button onClick={() => onSettle(bet.id, "won")}>
                      Mark Won
                    </button>
                    <button onClick={() => onSettle(bet.id, "lost")}>
                      Mark Lost
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </main>
  );
}

export default MyBets;
