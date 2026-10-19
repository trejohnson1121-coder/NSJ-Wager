export type PlacedBet = {
  id: number;
  label: string;
  legs: number;
  odds: number;
  stake: number;
  payout: number;
  status: "Pending" | "Won" | "Lost";
};

type MyBetsProps = {
  myBets: PlacedBet[];
};

function formatOdds(odds: number) {
  const rounded = Math.round(odds);
  return `${rounded > 0 ? "+" : ""}${rounded}`;
}

function MyBets({ myBets }: MyBetsProps) {
  return (
    <main className="my-bets">
      <h2>My Bets</h2>

      {myBets.length === 0 ? (
        <div className="no-games">
          <h3>No bets yet</h3>
          <p>Head to Sports to build your first bet slip.</p>
        </div>
      ) : (
        <div className="bet-history">
          {[...myBets].reverse().map((bet) => (
            <div className="bet-card" key={bet.id}>
              <div className="bet-card-header">
                <span className="bet-type">
                  {bet.legs > 1 ? `${bet.legs}-Leg Parlay` : "Single"}
                </span>
                <span className={`bet-status status-${bet.status.toLowerCase()}`}>
                  {bet.status}
                </span>
              </div>

              <h3>{bet.label}</h3>

              <div className="bet-card-stats">
                <div>
                  <span>Odds</span>
                  <strong>{formatOdds(bet.odds)}</strong>
                </div>
                <div>
                  <span>Stake</span>
                  <strong>${bet.stake.toFixed(2)}</strong>
                </div>
                <div>
                  <span>To Win</span>
                  <strong>${bet.payout.toFixed(2)}</strong>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </main>
  );
}

export default MyBets;
