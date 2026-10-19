import { useEffect, useState } from "react";
import "./App.css";
import { api, type Bet, type User } from "./api";
import {
  combineDecimalOdds,
  decimalToAmerican,
  formatAmerican,
} from "./odds";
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

// One pick on the bet slip. Named "Selection" so it doesn't clash with
// the backend's Bet type in api.ts.
type Selection = {
  id: string; // unique pick, e.g. "game-1-away"
  marketId: string; // the game or prop it belongs to, e.g. "game-1"
  label: string; // what was picked, e.g. "Boston Celtics"
  game: string; // e.g. "Boston Celtics vs. Los Angeles Lakers"
  sport: string; // e.g. "NBA"
  odds: number; // American odds, e.g. -140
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

// There's no login yet, so the app acts as one of the test users from
// backend/database.py: 1 = Joseph, 2 = Shamar, 3 = Navian.
const CURRENT_USER_ID = 1;

const BACKEND_DOWN_MESSAGE =
  "Can't reach the backend. Start it in another terminal: cd backend && source venv/bin/activate && uvicorn main:app --reload --port 8000";

type Account =
  | { user: User; bets: Bet[]; error: null }
  | { user: null; bets: null; error: string };

// Fetches the current user's balance and bets from the backend.
async function loadAccount(): Promise<Account> {
  try {
    const [user, bets] = await Promise.all([
      api.getUser(CURRENT_USER_ID),
      api.getBets(CURRENT_USER_ID),
    ]);
    return { user, bets, error: null };
  } catch {
    return { user: null, bets: null, error: BACKEND_DOWN_MESSAGE };
  }
}

function App() {
  const [selectedBets, setSelectedBets] = useState<Selection[]>([]);

  const [stake, setStake] = useState<string>("");

  // These come from the backend. null = still loading.
  const [user, setUser] = useState<User | null>(null);
  const [myBets, setMyBets] = useState<Bet[]>([]);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [placing, setPlacing] = useState(false);

  const [page, setPage] = useState("home");

  const [selectedSport, setSelectedSport] = useState("All");

  const [sportsTab, setSportsTab] = useState<"sports" | "players">(
    "sports",
  );

  const balance = user?.balance ?? null;
  const balanceText = balance === null ? "—" : `$${balance.toFixed(2)}`;

  // Puts freshly loaded backend data into state.
  const applyAccount = (account: Account) => {
    if (account.error !== null) {
      setBackendError(account.error);
      return;
    }
    setUser(account.user);
    setMyBets(account.bets);
    setBackendError(null);
  };

  // Reloads balance and bets (used after placing or settling a bet).
  const refresh = async () => applyAccount(await loadAccount());

  // Load once when the app opens.
  useEffect(() => {
    let cancelled = false;

    loadAccount().then((account) => {
      if (cancelled) return;
      if (account.error !== null) {
        setBackendError(account.error);
        return;
      }
      setUser(account.user);
      setMyBets(account.bets);
    });

    return () => {
      cancelled = true;
    };
  }, []);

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

  // Decimal odds for the whole slip (a single pick is just its own odds).
  const decimalOdds = combineDecimalOdds(selectedBets.map((bet) => bet.odds));
  const isParlay = selectedBets.length > 1;
  const stakeAmount = Number(stake);
  const payout =
    selectedBets.length > 0 && stakeAmount > 0 ? stakeAmount * decimalOdds : 0;

  const placeBet = async () => {
    if (selectedBets.length === 0) {
      alert("Please select a bet.");
      return;
    }

    if (stakeAmount <= 0 || isNaN(stakeAmount)) {
      alert("Please enter a valid stake.");
      return;
    }

    if (balance !== null && stakeAmount > balance) {
      alert("You do not have enough simulated money.");
      return;
    }

    setPlacing(true);

    try {
      await api.placeBet({
        user_id: CURRENT_USER_ID,
        game: selectedBets.map((bet) => bet.game).join(" | "),
        sport: isParlay
          ? [...new Set(selectedBets.map((bet) => bet.sport))].join(", ")
          : selectedBets[0].sport,
        pick: selectedBets.map((bet) => bet.label).join(" + "),
        amount: stakeAmount,
        odds: Number(decimalOdds.toFixed(4)), // backend wants decimal odds
      });

      alert(
        `${isParlay ? "Parlay" : "Bet"} placed! Potential payout: $${payout.toFixed(2)}`,
      );

      setSelectedBets([]);
      setStake("");
      await refresh();
    } catch (err) {
      alert(
        `Bet failed: ${err instanceof Error ? err.message : "unknown error"}`,
      );
    } finally {
      setPlacing(false);
    }
  };

  const settleBet = async (betId: number, status: "won" | "lost") => {
    try {
      await api.settleBet(betId, status);
      await refresh();
    } catch (err) {
      alert(
        `Couldn't settle bet: ${err instanceof Error ? err.message : "unknown error"}`,
      );
    }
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

        <div className="balance">Balance: {balanceText}</div>
      </header>

      {backendError && <div className="backend-error">{backendError}</div>}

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

              <strong>{balanceText}</strong>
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
                                game: `${game.awayTeam} vs. ${game.homeTeam}`,
                                sport: game.league,
                                odds: game.awayOdds,
                              })
                            }
                          >
                            <span>{game.awayTeam}</span>

                            <strong>{formatAmerican(game.awayOdds)}</strong>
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
                                game: `${game.awayTeam} vs. ${game.homeTeam}`,
                                sport: game.league,
                                odds: game.homeOdds,
                              })
                            }
                          >
                            <span>{game.homeTeam}</span>

                            <strong>{formatAmerican(game.homeOdds)}</strong>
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
                            game: `${prop.player} ${prop.stat}`,
                            sport: prop.league,
                            odds: prop.overOdds,
                          })
                        }
                      >
                        <span>Over {prop.line}</span>

                        <strong>{formatAmerican(prop.overOdds)}</strong>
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
                            game: `${prop.player} ${prop.stat}`,
                            sport: prop.league,
                            odds: prop.underOdds,
                          })
                        }
                      >
                        <span>Under {prop.line}</span>

                        <strong>{formatAmerican(prop.underOdds)}</strong>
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
                      <p>Odds: {formatAmerican(bet.odds)}</p>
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
                    {formatAmerican(decimalToAmerican(decimalOdds))}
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
                  disabled={placing || backendError !== null}
                >
                  {placing ? "Placing..." : "Place Simulated Bet"}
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
      {page === "my-bets" && <MyBets bets={myBets} onSettle={settleBet} />}

      {/* Profile */}
      {page === "profile" && (
        <main className="home-page">
          <h2>Profile</h2>

          <p>Welcome to your NSJ Wager profile.</p>

          <div className="home-card">
            <h3>Account Balance</h3>

            <strong>{balanceText}</strong>

            <p>This application uses simulated money for educational purposes.</p>
          </div>
        </main>
      )}
    </div>
  );
}

export default App;