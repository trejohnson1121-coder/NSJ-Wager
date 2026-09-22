type Bet = {
  team: string;
  odds: number;
  stake: number;
  payout: number;
  status: string;
};

type MyBetsProps = {
  myBets: Bet[];
};

function MyBets({ myBets }: MyBetsProps) {
  return (
    <div className="my-bets">
      <h1>My Bets</h1>

      {myBets.length === 0 ? (
        <p>You haven't placed any bets yet.</p>
      ) : (
        <div className="bet-history">
          <h2>Bet History</h2>

          {myBets.map((bet, index) => (
            <div className="bet-card" key={index}>
              <h3>
                {bet.team} ({bet.odds > 0 ? "+" : ""}
                {bet.odds})
              </h3>

              <p>Stake: ${bet.stake.toFixed(2)}</p>

              <p>Potential Payout: ${bet.payout.toFixed(2)}</p>

              <p>Status: {bet.status}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default MyBets;
