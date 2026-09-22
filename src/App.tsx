import { useState } from "react";
import "./App.css";
import MyBets from "./pages/MyBets";

type Game = {
  id: number;
  league: string;
  awayTeam: string;
  homeTeam: string;
  awayOdds: number;
  homeOdds: number;
};

const games: Game[] = [
  {
    id: 1,
    league: "NBA",
    awayTeam: "Los Angeles Lakers",
    homeTeam: "Boston Celtics",
    awayOdds: 120,
    homeOdds: -140,
  },
  {
    id: 2,
    league: "NFL",
    awayTeam: "Dallas Cowboys",
    homeTeam: "Philadelphia Eagles",
    awayOdds: 135,
    homeOdds: -155,
  },
  {
    id: 3,
    league: "NBA",
    awayTeam: "Golden State Warriors",
    homeTeam: "Miami Heat",
    awayOdds: -110,
    homeOdds: -110,
  },
];

function calculatePayout(odds: number, stake: number) {
  if (odds > 0) {
    return stake + (stake * odds) / 100;
  }

  return stake + (stake * 100) / Math.abs(odds);
}

function App() {
  const [selectedBet, setSelectedBet] = useState<{
    team: string;
    odds: number;
  } | null>(null);

  const [stake, setStake] = useState<number>(0);
  const [balance, setBalance] = useState<number>(500);
  const [page, setPage] = useState("home");
  const [selectedSport, setSelectedSport] = useState("All");

  const [myBets, setMyBets] = useState<
    {
      team: string;
      odds: number;
      stake: number;
      payout: number;
      status: string;
    }[]
  >([]);

  const addBet = (team: string, odds: number) => {
    setSelectedBet({
      team,
      odds,
    });
  };

  const removeBet = () => {
    setSelectedBet(null);
    setStake(0);
  };

  const payout = selectedBet ? calculatePayout(selectedBet.odds, stake) : 0;

  const placeBet = () => {
    if (!selectedBet) {
      alert("Please select a bet.");
      return;
    }

    if (stake <= 0) {
      alert("Please enter a valid stake.");
      return;
    }

    if (stake > balance) {
      alert("You do not have enough simulated money.");
      return;
    }

    setBalance(balance - stake);

    setMyBets([
      ...myBets,
      {
        team: selectedBet.team,
        odds: selectedBet.odds,
        stake: stake,
        payout: payout,
        status: "Pending",
      },
    ]);

    alert(
      `Bet placed on ${selectedBet.team}! Potential payout: $${payout.toFixed(
        2,
      )}`,
    );

    setSelectedBet(null);
    setStake(0);
  };

  return (
    <div className="app">
      <header className="navbar">
        <h1>NSJ Wager</h1>

        <nav>
          <button onClick={() => setPage("home")}>Home</button>

          <button onClick={() => setPage("sports")}>Sports</button>

          <button onClick={() => setPage("my-bets")}>My Bets</button>

          <button onClick={() => setPage("profile")}>Profile</button>
        </nav>

        <div className="balance">Balance: ${balance.toFixed(2)}</div>
      </header>

      {page === "home" && (
        <main className="home-page">
          <h2>Welcome to NSJ Wager</h2>

          <p>Simulated sports betting using virtual money.</p>

          <div className="home-cards">
            <div className="home-card">
              <h3>Sports</h3>

              <p>Browse available games and betting odds.</p>

              <button onClick={() => setPage("sports")}>View Sports</button>
            </div>

            <div className="home-card">
              <h3>My Bets</h3>

              <p>View your simulated betting history.</p>

              <button onClick={() => setPage("my-bets")}>View My Bets</button>
            </div>

            <div className="home-card">
              <h3>Your Balance</h3>

              <p>Available simulated funds</p>

              <strong>${balance.toFixed(2)}</strong>
            </div>
          </div>
        </main>
      )}

      {page === "sports" && (
        <main className="main-content">
          <section className="sports-section">
            <h2>Sports</h2>

            <div className="sports-buttons">
              <button onClick={() => setSelectedSport("NBA")}>🏀 NBA</button>

              <button onClick={() => setSelectedSport("NFL")}>🏈 NFL</button>

              <button onClick={() => setSelectedSport("MLB")}>⚾ MLB</button>

              <button onClick={() => setSelectedSport("Soccer")}>
                ⚽ Soccer
              </button>

              <button onClick={() => setSelectedSport("All")}>
                All Sports
              </button>
            </div>

            <h2>Today's Games</h2>

            <div className="games">
              {games
                .filter(
                  (game) =>
                    selectedSport === "All" || game.league === selectedSport,
                )
                .map((game) => (
                  <div className="game-card" key={game.id}>
                    <span className="league">{game.league}</span>

                    <h3>
                      {game.awayTeam} vs. {game.homeTeam}
                    </h3>

                    <div className="odds">
                      <button
                        onClick={() => addBet(game.awayTeam, game.awayOdds)}
                      >
                        <span>{game.awayTeam}</span>

                        <strong>
                          {game.awayOdds > 0 ? "+" : ""}
                          {game.awayOdds}
                        </strong>
                      </button>

                      <button
                        onClick={() => addBet(game.homeTeam, game.homeOdds)}
                      >
                        <span>{game.homeTeam}</span>

                        <strong>
                          {game.homeOdds > 0 ? "+" : ""}
                          {game.homeOdds}
                        </strong>
                      </button>
                    </div>
                  </div>
                ))}
            </div>
          </section>

          <aside className="bet-slip">
            <h2>Bet Slip</h2>

            {!selectedBet ? (
              <p>Select an odd to add a bet.</p>
            ) : (
              <>
                <div className="bet">
                  <span>
                    {selectedBet.team} ({selectedBet.odds > 0 ? "+" : ""}
                    {selectedBet.odds})
                  </span>

                  <button onClick={removeBet}>×</button>
                </div>

                <label>Stake</label>

                <input
                  type="number"
                  placeholder="Enter stake"
                  min="1"
                  value={stake || ""}
                  onChange={(e) => setStake(Number(e.target.value))}
                />

                <div className="payout">
                  <span>Potential Payout</span>

                  <strong>${payout.toFixed(2)}</strong>
                </div>

                <button className="place-bet" onClick={placeBet}>
                  Place Simulated Bet
                </button>
              </>
            )}
          </aside>
        </main>
      )}

      {page === "my-bets" && <MyBets myBets={myBets} />}

      {page === "profile" && (
        <main className="home-page">
          <h2>Profile</h2>

          <p>Your NSJ Wager profile will go here.</p>
        </main>
      )}
    </div>
  );
}

export default App;
