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

type PlayerProp = {
  id: number;
  league: string;
  player: string;
  team: string;
  stat: string;
  line: number;
  overOdds: number;
  underOdds: number;
};

type Bet = {
  team: string;
  odds: number;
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

const playerProps: PlayerProp[] = [
  {
    id: 1,
    league: "NBA",
    player: "LeBron James",
    team: "Los Angeles Lakers",
    stat: "Points",
    line: 25.5,
    overOdds: -110,
    underOdds: -110,
  },
  {
    id: 2,
    league: "NBA",
    player: "Jayson Tatum",
    team: "Boston Celtics",
    stat: "Points",
    line: 27.5,
    overOdds: -115,
    underOdds: -105,
  },
  {
    id: 3,
    league: "NBA",
    player: "Stephen Curry",
    team: "Golden State Warriors",
    stat: "Three Pointers Made",
    line: 3.5,
    overOdds: -120,
    underOdds: -100,
  },
  {
    id: 4,
    league: "NFL",
    player: "Dak Prescott",
    team: "Dallas Cowboys",
    stat: "Passing Yards",
    line: 275.5,
    overOdds: -110,
    underOdds: -110,
  },
];

function calculatePayout(odds: number, stake: number) {
  if (odds > 0) {
    return stake + (stake * odds) / 100;
  }

  return stake + (stake * 100) / Math.abs(odds);
}

function calculateParlayOdds(bets: Bet[]) {
  let decimalOdds = 1;

  bets.forEach((bet) => {
    if (bet.odds > 0) {
      decimalOdds *= 1 + bet.odds / 100;
    } else {
      decimalOdds *= 1 + 100 / Math.abs(bet.odds);
    }
  });

  return (decimalOdds - 1) * 100;
}

function App() {
  const [selectedBets, setSelectedBets] = useState<Bet[]>([]);

  const [stake, setStake] = useState<string>("");

  const [balance, setBalance] = useState<number>(500);

  const [page, setPage] = useState("home");

  const [selectedSport, setSelectedSport] = useState("All");

  const [sportsTab, setSportsTab] = useState<
    "sports" | "players"
  >("sports");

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
    const alreadySelected = selectedBets.some(
      (bet) => bet.team === team,
    );

    if (alreadySelected) {
      return;
    }

    setSelectedBets([
      ...selectedBets,
      {
        team,
        odds,
      },
    ]);
  };

  const removeBet = (team: string) => {
    setSelectedBets(
      selectedBets.filter((bet) => bet.team !== team),
    );
  };

  const clearBets = () => {
    setSelectedBets([]);
    setStake("");
  };

  const parlayOdds =
    selectedBets.length > 0
      ? calculateParlayOdds(selectedBets)
      : 0;

  const payout =
  selectedBets.length > 0
    ? calculatePayout(parlayOdds, Number(stake))
    : 0;

  const placeBet = () => {
    if (selectedBets.length === 0) {
      alert("Please select a bet.");
      return;
    }

    if (Number(stake) <= 0 || isNaN(Number(stake))) {
      alert("Please enter a valid stake.");
      return;
    }

    if (Number(stake) > balance) {
      alert("You do not have enough simulated money.");
      return;
    }

    setBalance(balance - Number(stake));

    const betNames = selectedBets
      .map((bet) => bet.team)
      .join(" + ");

    setMyBets([
      ...myBets,
      {
        team: betNames,
        odds: parlayOdds,
        stake: Number(stake),
        payout: payout,
        status: "Pending",
      },
    ]);

    alert(
      `Parlay placed! Potential payout: $${payout.toFixed(
        2,
      )}`,
    );

    setSelectedBets([]);
    setStake("");
  };

  return (
    <div className="app">
      {/* Navigation */}
      <header className="navbar">
        <h1>NSJ Wager</h1>

        <nav>
          <button onClick={() => setPage("home")}>
            Home
          </button>

          <button onClick={() => setPage("sports")}>
            Sports
          </button>

          <button onClick={() => setPage("my-bets")}>
            My Bets
          </button>

          <button onClick={() => setPage("profile")}>
            Profile
          </button>
        </nav>

        <div className="balance">
          Balance: ${balance.toFixed(2)}
        </div>
      </header>

      {/* Home Page */}
      {page === "home" && (
        <main className="home-page">
          <h2>Welcome to NSJ Wager</h2>

          <p>
            A simulated sports betting experience using fake
            money.
          </p>

          <div className="home-cards">
            <div className="home-card">
              <h3>Sports</h3>

              <p>
                View games and choose your simulated bets.
              </p>

              <button onClick={() => setPage("sports")}>
                View Sports
              </button>
            </div>

            <div className="home-card">
              <h3>My Bets</h3>

              <p>
                View your simulated betting history.
              </p>

              <button onClick={() => setPage("my-bets")}>
                View My Bets
              </button>
            </div>

            <div className="home-card">
              <h3>Balance</h3>

              <strong>
                ${balance.toFixed(2)}
              </strong>
            </div>
          </div>
        </main>
      )}

      {/* Sports Page */}
      {page === "sports" && (
        <main className="main-content">
          <section className="sports-section">
            <h2>Sports</h2>

            {/* Sports Tabs */}
            <div className="sports-tabs">
              <button
                className={
                  sportsTab === "sports"
                    ? "active-tab"
                    : ""
                }
                onClick={() => setSportsTab("sports")}
              >
                🏆 Sports
              </button>

              <button
                className={
                  sportsTab === "players"
                    ? "active-tab"
                    : ""
                }
                onClick={() => setSportsTab("players")}
              >
                👤 Player Props
              </button>
            </div>

            {/* Team Sports */}
            {sportsTab === "sports" && (
              <>
                <div className="sports-buttons">
                  <button
                    onClick={() =>
                      setSelectedSport("NBA")
                    }
                  >
                    🏀 NBA
                  </button>

                  <button
                    onClick={() =>
                      setSelectedSport("NFL")
                    }
                  >
                    🏈 NFL
                  </button>

                  <button
                    onClick={() =>
                      setSelectedSport("MLB")
                    }
                  >
                    ⚾ MLB
                  </button>

                  <button
                    onClick={() =>
                      setSelectedSport("Soccer")
                    }
                  >
                    ⚽ Soccer
                  </button>

                  <button
                    onClick={() =>
                      setSelectedSport("All")
                    }
                  >
                    All Sports
                  </button>
                </div>

                <h2>Today's Games</h2>

                <div className="games">
                  {games
                    .filter(
                      (game) =>
                        selectedSport === "All" ||
                        game.league === selectedSport,
                    )
                    .map((game) => (
                      <div
                        className="game-card"
                        key={game.id}
                      >
                        <span className="league">
                          {game.league}
                        </span>

                        <h3>
                          {game.awayTeam} vs.{" "}
                          {game.homeTeam}
                        </h3>

                        <div className="odds">
                          <button
                            onClick={() =>
                              addBet(
                                game.awayTeam,
                                game.awayOdds,
                              )
                            }
                          >
                            <span>
                              {game.awayTeam}
                            </span>

                            <strong>
                              {game.awayOdds > 0
                                ? "+"
                                : ""}
                              {game.awayOdds}
                            </strong>
                          </button>

                          <button
                            onClick={() =>
                              addBet(
                                game.homeTeam,
                                game.homeOdds,
                              )
                            }
                          >
                            <span>
                              {game.homeTeam}
                            </span>

                            <strong>
                              {game.homeOdds > 0
                                ? "+"
                                : ""}
                              {game.homeOdds}
                            </strong>
                          </button>
                        </div>
                      </div>
                    ))}
                </div>
              </>
            )}

            {/* Player Props */}
            {sportsTab === "players" && (
              <>
                <h2>Player Props</h2>

                <div className="games">
                  {playerProps.map((prop) => (
                    <div
                      className="game-card"
                      key={prop.id}
                    >
                      <span className="league">
                        {prop.league}
                      </span>

                      <h3>
                        {prop.player} - {prop.stat}
                      </h3>

                      <p>
                        {prop.team} | Line: {prop.line}
                      </p>

                      <div className="odds">
                        <button
                          onClick={() =>
                            addBet(
                              `${prop.player} Over ${prop.line} ${prop.stat}`,
                              prop.overOdds,
                            )
                          }
                        >
                          <span>
                            Over {prop.line}
                          </span>

                          <strong>
                            {prop.overOdds > 0
                              ? "+"
                              : ""}
                            {prop.overOdds}
                          </strong>
                        </button>

                        <button
                          onClick={() =>
                            addBet(
                              `${prop.player} Under ${prop.line} ${prop.stat}`,
                              prop.underOdds,
                            )
                          }
                        >
                          <span>
                            Under {prop.line}
                          </span>

                          <strong>
                            {prop.underOdds > 0
                              ? "+"
                              : ""}
                            {prop.underOdds}
                          </strong>
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </section>

          {/* Bet Slip */}
          <aside className="bet-slip">
            <h2>Bet Slip</h2>

            {selectedBets.length === 0 ? (
              <p>
                Select an odd to add a bet.
              </p>
            ) : (
              <>
                <p>
                  <strong>
                    {selectedBets.length} Selection
                    {selectedBets.length !== 1
                      ? "s"
                      : ""}
                  </strong>
                </p>

                {selectedBets.map((bet) => (
                  <div
                    className="bet"
                    key={bet.team}
                  >
                    <div>
                      <strong>
                        {bet.team}
                      </strong>

                      <p>
                        Odds:{" "}
                        {bet.odds > 0 ? "+" : ""}
                        {bet.odds}
                      </p>
                    </div>

                    <button
                      onClick={() =>
                        removeBet(bet.team)
                      }
                    >
                      ✕
                    </button>
                  </div>
                ))}

                <p>
                  Parlay Odds:{" "}
                  <strong>
                    {parlayOdds > 0 ? "+" : ""}
                    {parlayOdds.toFixed(0)}
                  </strong>
                </p>

                <label>
                  Stake
                </label>

                <input
  type="number"
  min="0"
  value={stake}
  onChange={(e) =>
    setStake(e.target.value)
  }
  placeholder="Enter stake"
/>

                <p>
                  Potential Payout:{" "}
                  <strong>
                    ${payout.toFixed(2)}
                  </strong>
                </p>

                <button
                  className="place-bet"
                  onClick={placeBet}
                >
                  Place Simulated Bet
                </button>

                <button
                  onClick={clearBets}
                  style={{
                    width: "100%",
                    marginTop: "10px",
                    padding: "10px",
                    border: "none",
                    borderRadius: "8px",
                    cursor: "pointer",
                  }}
                >
                  Clear Bet Slip
                </button>
              </>
            )}
          </aside>
        </main>
      )}

      {/* My Bets */}
      {page === "my-bets" && (
        <MyBets myBets={myBets} />
      )}

      {/* Profile */}
      {page === "profile" && (
        <main className="home-page">
          <h2>Profile</h2>

          <p>
            Welcome to your NSJ Wager profile.
          </p>

          <div className="home-card">
            <h3>Account Balance</h3>

            <strong>
              ${balance.toFixed(2)}
            </strong>

            <p>
              This application uses simulated money
              for educational purposes.
            </p>
          </div>
        </main>
      )}
    </div>
  );
}

export default App;