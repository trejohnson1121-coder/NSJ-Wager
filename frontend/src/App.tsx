import { useState } from "react";
import "./App.css";
import MyBets, { type PlacedBet } from "./pages/MyBets";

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

// One pick on the bet slip. Named "Selection" so it doesn't clash with
// the backend's Bet type in api.ts.
type Selection = {
  id: string; // unique pick, e.g. "game-1-away"
  marketId: string; // the game or prop it belongs to, e.g. "game-1"
  label: string;
  odds: number;
};

const games: Game[] = [
  {
    id: 1,
    league: "NBA",
    homeTeam: "Los Angeles Lakers",
    awayTeam: "Boston Celtics",
    homeOdds: 120,
    awayOdds: -140,
  },
  {
    id: 2,
    league: "NBA",
    homeTeam: "Golden State Warriors",
    awayTeam: "Miami Heat",
    homeOdds: -110,
    awayOdds: -110,
  },
  {
    id: 3,
    league: "NFL",
    homeTeam: "Dallas Cowboys",
    awayTeam: "Philadelphia Eagles",
    homeOdds: 135,
    awayOdds: -155,
  },
  {
    id: 4,
    league: "NFL",
    homeTeam: "Kansas City Chiefs",
    awayTeam: "Buffalo Bills",
    homeOdds: -120,
    awayOdds: 100,
  },
  {
    id: 5,
    league: "MLB",
    homeTeam: "New York Yankees",
    awayTeam: "Boston Red Sox",
    homeOdds: -125,
    awayOdds: 105,
  },
  {
    id: 6,
    league: "Soccer",
    homeTeam: "Manchester City",
    awayTeam: "Arsenal",
    homeOdds: -110,
    awayOdds: 275,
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

function formatOdds(odds: number) {
  const rounded = Math.round(odds);
  return `${rounded > 0 ? "+" : ""}${rounded}`;
}

function calculateParlayOdds(bets: Selection[]) {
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
  const [selectedBets, setSelectedBets] = useState<Selection[]>([]);

  const [stake, setStake] = useState<string>("");

  const [balance, setBalance] = useState<number>(500);

  const [page, setPage] = useState("home");

  const [selectedSport, setSelectedSport] = useState("All");

  const [sportsTab, setSportsTab] = useState<"sports" | "players">(
    "sports",
  );

  const [myBets, setMyBets] = useState<PlacedBet[]>([]);

  // Adds a pick to the slip. Only one pick per game/prop is allowed:
  // clicking the same pick again removes it, and clicking the other side
  // of the same game/prop swaps it in.
  const addBet = (selection: Selection) => {
    const sameMarket = selectedBets.find(
      (bet) => bet.marketId === selection.marketId,
    );

    if (sameMarket?.id === selection.id) {
      removeBet(selection.id);
      return;
    }

    setSelectedBets([
      ...selectedBets.filter((bet) => bet.marketId !== selection.marketId),
      selection,
    ]);
  };

  const removeBet = (id: string) => {
    setSelectedBets(selectedBets.filter((bet) => bet.id !== id));
  };

  const isSelected = (id: string) =>
    selectedBets.some((bet) => bet.id === id);

  const clearBets = () => {
    setSelectedBets([]);
    setStake("");
  };

  const parlayOdds =
    selectedBets.length > 0 ? calculateParlayOdds(selectedBets) : 0;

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

    const betNames = selectedBets.map((bet) => bet.label).join(" + ");
    const isParlay = selectedBets.length > 1;

    setMyBets([
      ...myBets,
      {
        id: Date.now(),
        label: betNames,
        legs: selectedBets.length,
        odds: isParlay ? parlayOdds : selectedBets[0].odds,
        stake: Number(stake),
        payout: payout,
        status: "Pending",
      },
    ]);

    alert(
      `${isParlay ? "Parlay" : "Bet"} placed! Potential payout: $${payout.toFixed(2)}`,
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
          <button
            className={page === "home" ? "active-nav" : ""}
            onClick={() => setPage("home")}
          >
            Home
          </button>

          <button
            className={page === "sports" ? "active-nav" : ""}
            onClick={() => setPage("sports")}
          >
            Sports
          </button>

          <button
            className={page === "my-bets" ? "active-nav" : ""}
            onClick={() => setPage("my-bets")}
          >
            My Bets
          </button>

          <button
            className={page === "profile" ? "active-nav" : ""}
            onClick={() => setPage("profile")}
          >
            Profile
          </button>
        </nav>

        <div className="balance">Balance: ${balance.toFixed(2)}</div>
      </header>

      {/* Home Page */}
      {page === "home" && (
        <main className="home-page">
          <h2>Welcome to NSJ Wager</h2>

          <p>A simulated sports betting experience using fake money.</p>

          <div className="home-cards">
            <div className="home-card">
              <h3>Sports</h3>

              <p>View games and choose your simulated bets.</p>

              <button onClick={() => setPage("sports")}>
                View Sports
              </button>
            </div>

            <div className="home-card">
              <h3>My Bets</h3>

              <p>View your simulated betting history.</p>

              <button onClick={() => setPage("my-bets")}>
                View My Bets
              </button>
            </div>

            <div className="home-card">
              <h3>Balance</h3>

              <strong>${balance.toFixed(2)}</strong>
            </div>
          </div>
        </main>
      )}

      {/* Sports Page */}
      {page === "sports" && (
        <div className="main-content">
          <section className="sports-section">
            <h2>Sports</h2>

            {/* Sports / Player Props Tabs */}
            <div className="sports-tabs">
              <button
                className={sportsTab === "sports" ? "active-tab" : ""}
                onClick={() => setSportsTab("sports")}
              >
                Sports
              </button>

              <button
                className={sportsTab === "players" ? "active-tab" : ""}
                onClick={() => setSportsTab("players")}
              >
                Player Props
              </button>
            </div>

            {/* Team Sports */}
            {sportsTab === "sports" && (
              <>
                <div className="sports-buttons">
                  {["All", "NBA", "NFL", "MLB", "Soccer"].map((sport) => (
                    <button
                      key={sport}
                      className={
                        selectedSport === sport ? "selected-sport" : ""
                      }
                      onClick={() => setSelectedSport(sport)}
                    >
                      {sport}
                    </button>
                  ))}
                </div>

                <div className="games">
                  {games
                    .filter(
                      (game) =>
                        selectedSport === "All" ||
                        game.league === selectedSport,
                    )
                    .map((game) => (
                      <div className="game-card" key={game.id}>
                        <p className="league">{game.league}</p>

                        <h3>
                          {game.awayTeam} vs. {game.homeTeam}
                        </h3>

                        <div className="odds">
                          <button
                            className={
                              isSelected(`game-${game.id}-away`)
                                ? "selected-odds"
                                : ""
                            }
                            onClick={() =>
                              addBet({
                                id: `game-${game.id}-away`,
                                marketId: `game-${game.id}`,
                                label: game.awayTeam,
                                odds: game.awayOdds,
                              })
                            }
                          >
                            <span>{game.awayTeam}</span>

                            <strong>{formatOdds(game.awayOdds)}</strong>
                          </button>

                          <button
                            className={
                              isSelected(`game-${game.id}-home`)
                                ? "selected-odds"
                                : ""
                            }
                            onClick={() =>
                              addBet({
                                id: `game-${game.id}-home`,
                                marketId: `game-${game.id}`,
                                label: game.homeTeam,
                                odds: game.homeOdds,
                              })
                            }
                          >
                            <span>{game.homeTeam}</span>

                            <strong>{formatOdds(game.homeOdds)}</strong>
                          </button>
                        </div>
                      </div>
                    ))}

                  {games.filter(
                    (game) =>
                      selectedSport === "All" ||
                      game.league === selectedSport,
                  ).length === 0 && (
                    <div className="no-games">
                      <h3>No games available</h3>
                      <p>
                        There are currently no games available for{" "}
                        {selectedSport}.
                      </p>
                    </div>
                  )}
                </div>
              </>
            )}

            {/* Player Props */}
            {sportsTab === "players" && (
              <div className="games">
                {playerProps.map((prop) => (
                  <div className="game-card" key={prop.id}>
                    <p className="league">{prop.league}</p>

                    <h3>
                      {prop.player} — {prop.stat}
                    </h3>

                    <p>
                      {prop.team} | Line: <strong>{prop.line}</strong>
                    </p>

                    <div className="odds">
                      <button
                        className={
                          isSelected(`prop-${prop.id}-over`)
                            ? "selected-odds"
                            : ""
                        }
                        onClick={() =>
                          addBet({
                            id: `prop-${prop.id}-over`,
                            marketId: `prop-${prop.id}`,
                            label: `${prop.player} Over ${prop.line} ${prop.stat}`,
                            odds: prop.overOdds,
                          })
                        }
                      >
                        <span>Over {prop.line}</span>

                        <strong>{formatOdds(prop.overOdds)}</strong>
                      </button>

                      <button
                        className={
                          isSelected(`prop-${prop.id}-under`)
                            ? "selected-odds"
                            : ""
                        }
                        onClick={() =>
                          addBet({
                            id: `prop-${prop.id}-under`,
                            marketId: `prop-${prop.id}`,
                            label: `${prop.player} Under ${prop.line} ${prop.stat}`,
                            odds: prop.underOdds,
                          })
                        }
                      >
                        <span>Under {prop.line}</span>

                        <strong>{formatOdds(prop.underOdds)}</strong>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Bet Slip */}
          <aside className="bet-slip">
            <h2>Bet Slip</h2>

            {selectedBets.length === 0 ? (
              <p>Select an odd to add a bet.</p>
            ) : (
              <>
                <p>
                  <strong>
                    {selectedBets.length} Selection
                    {selectedBets.length !== 1 ? "s" : ""}
                  </strong>
                </p>

                {selectedBets.map((bet) => (
                  <div className="bet" key={bet.id}>
                    <div>
                      <strong>{bet.label}</strong>
                      <p>Odds: {formatOdds(bet.odds)}</p>
                    </div>

                    <button
                      onClick={() => removeBet(bet.id)}
                      aria-label={`Remove ${bet.label}`}
                    >
                      ×
                    </button>
                  </div>
                ))}

                <p>
                  {selectedBets.length > 1 ? "Parlay Odds" : "Odds"}:{" "}
                  <strong>
                    {formatOdds(
                      selectedBets.length > 1
                        ? parlayOdds
                        : selectedBets[0].odds,
                    )}
                  </strong>
                </p>

                <label htmlFor="stake">Stake</label>

                <input
                  id="stake"
                  type="number"
                  min="0"
                  value={stake}
                  onChange={(e) => setStake(e.target.value)}
                  placeholder="Enter stake"
                />

                <p>
                  Potential Payout: <strong>${payout.toFixed(2)}</strong>
                </p>

                <button
                  className="place-bet"
                  onClick={placeBet}
                  disabled={selectedBets.length === 0}
                >
                  Place Simulated Bet
                </button>

                <button className="clear-bets" onClick={clearBets}>
                  Clear Bet Slip
                </button>
              </>
            )}
          </aside>
        </div>
      )}

      {/* My Bets */}
      {page === "my-bets" && <MyBets myBets={myBets} />}

      {/* Profile */}
      {page === "profile" && (
        <main className="home-page">
          <h2>Profile</h2>

          <p>Welcome to your NSJ Wager profile.</p>

          <div className="home-card">
            <h3>Account Balance</h3>

            <strong>${balance.toFixed(2)}</strong>

            <p>This application uses simulated money for educational purposes.</p>
          </div>
        </main>
      )}
    </div>
  );
}

export default App;