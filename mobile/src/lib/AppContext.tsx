// App-wide state shared by every screen: the user, their bets, their ledger,
// group bets, and the bet slip. Screens call useApp() to read it or change it.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { API_URL, ApiError, api, setAuthToken, type Bet, type GroupBet, type Pick, type Poll, type PublicUser, type Transaction, type User } from "./api";
import { isBettable, toGame, type BettableGame, type Game } from "./data";
import { americanToDecimal, combineDecimalOdds } from "./odds";
import { loadToken, saveToken } from "./session";

// Who is using the app comes from log-in (screens: src/app/login.tsx).
// The token is saved on the device (session.ts) and sent with every request (api.ts).

/** One pick on the bet slip. */
export type Selection = {
  id: string; // unique pick, e.g. "game-1-away"
  marketId: string; // the game or prop it belongs to, e.g. "game-1"
  gameId: string; // the real game, so the pick can be dropped when it starts
  ref: Pick; // what the backend needs to settle it
  label: string; // what was picked, e.g. "Boston Celtics"
  game: string; // e.g. "Boston Celtics vs. Los Angeles Lakers"
  sport: string; // e.g. "NBA"
  odds: number; // American odds, e.g. -140
};

/** What the Create Group Bet form sends. Odds are American; we convert before sending. */
export type NewGroupBet = {
  name: string;
  game: string;
  sport: string;
  pick: string;
  americanOdds: number;
  buyIn: number;
  ref: Pick;
};

type AppState = {
  /** The logged-in user's id, or 0 when nobody is logged in. */
  currentUserId: number;
  /** False until we've checked for a saved log-in, so screens don't flash the login page. */
  authReady: boolean;
  logIn: (username: string, password: string) => Promise<void>;
  signUp: (username: string, displayName: string, password: string, birthDate: string) => Promise<void>;
  logOut: () => Promise<void>;
  confirmAge: (birthDate: string) => Promise<void>;
  deleteAccount: (password: string) => Promise<void>;
  users: PublicUser[];
  user: User | null;
  bets: Bet[];
  transactions: Transaction[];
  groupBets: GroupBet[];
  /** Upcoming games you can bet on. */
  games: BettableGame[];
  /** Games being played right now. */
  liveGames: Game[];
  /** "Who wins?" votes by game id. */
  polls: Record<string, Poll>;
  vote: (gameId: string, side: "home" | "away") => Promise<void>;
  backendError: string | null;
  loading: boolean;
  refresh: () => Promise<void>;

  slip: Selection[];
  toggleSelection: (s: Selection) => void;
  removeSelection: (id: string) => void;
  clearSlip: () => void;
  isSelected: (id: string) => boolean;
  slipDecimalOdds: number;

  placeBet: (stake: number) => Promise<Bet>;
  settleBet: (betId: number, status: "won" | "lost") => Promise<void>;
  deposit: (amount: number) => Promise<void>;
  withdraw: (amount: number) => Promise<void>;

  createGroupBet: (group: NewGroupBet) => Promise<GroupBet>;
  joinGroupBet: (groupId: number) => Promise<void>;
  settleGroupBet: (groupId: number, status: "won" | "lost") => Promise<void>;
};

const AppContext = createContext<AppState | null>(null);

const backendDownMessage = () =>
  `Can't reach the backend at ${API_URL}. Start it with: uvicorn main:app --reload --host 0.0.0.0 --port 8000`;

type Schedule = { games: BettableGame[]; liveGames: Game[]; polls: Poll[] };

/** Upcoming and live games. */
async function loadSchedule(): Promise<Schedule> {
  const [upcoming, live, polls] = await Promise.all([
    api.getGames(),
    api.getLiveGames().catch(() => []), // upcoming games still work without live scores
    api.getPolls().catch(() => []),
  ]);
  return { games: upcoming.map(toGame).filter(isBettable), liveGames: live.map(toGame), polls };
}

const SCHEDULE_REFRESH_MS = 60_000;

type Loaded =
  | {
      ok: true;
      user: User;
      bets: Bet[];
      transactions: Transaction[];
      groupBets: GroupBet[];
      users: PublicUser[];
      schedule: Schedule;
    }
  | { ok: false; loggedOut: boolean };

/** Fetches everything the screens need for one user, in parallel. */
async function loadAll(userId: number): Promise<Loaded> {
  try {
    const [user, bets, transactions, groupBets, users, schedule] = await Promise.all([
      api.getUser(userId),
      api.getBets(userId),
      api.getTransactions(userId),
      api.getGroupBets(),
      api.getUsers(),
      loadSchedule(),
    ]);
    return { ok: true, user, bets, transactions, groupBets, users, schedule };
  } catch (err) {
    // 401 = the saved log-in expired or was logged out somewhere else.
    return { ok: false, loggedOut: err instanceof ApiError && err.status === 401 };
  }
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [currentUserId, setUserId] = useState(0);
  const [authReady, setAuthReady] = useState(false);
  const [users, setUsers] = useState<PublicUser[]>([]);
  const [user, setUser] = useState<User | null>(null);
  const [bets, setBets] = useState<Bet[]>([]);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [groupBets, setGroupBets] = useState<GroupBet[]>([]);
  const [{ games, liveGames }, setSchedule] = useState<Omit<Schedule, "polls">>({ games: [], liveGames: [] });
  const [polls, setPolls] = useState<Record<string, Poll>>({});
  const [backendError, setBackendError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [slip, setSlip] = useState<Selection[]>([]);

  // Forgets the log-in and everything that belonged to it.
  const clearSession = useCallback(async () => {
    setAuthToken(null);
    await saveToken(null);
    setUserId(0);
    setUser(null);
    setBets([]);
    setTransactions([]);
    setGroupBets([]);
    setSlip([]);
  }, []);

  // On start: is there a saved log-in, and does the backend still accept it?
  useEffect(() => {
    (async () => {
      const token = await loadToken();
      if (token) {
        setAuthToken(token);
        try {
          setUserId((await api.me()).id);
        } catch (err) {
          if (err instanceof ApiError && err.status === 401) await saveToken(null);
          setAuthToken(null); // backend unreachable or token rejected: show the login screen
        }
      }
      setAuthReady(true);
    })();
  }, []);

  const startSession = useCallback(async (token: string, id: number) => {
    setAuthToken(token);
    await saveToken(token);
    setSlip([]);
    setLoading(true);
    setUserId(id);
  }, []);

  const logIn = useCallback(
    async (username: string, password: string) => {
      const s = await api.logIn(username, password);
      await startSession(s.token, s.user.id);
    },
    [startSession],
  );

  const signUp = useCallback(
    async (username: string, displayName: string, password: string, birthDate: string) => {
      const s = await api.signUp(username, displayName, password, birthDate);
      await startSession(s.token, s.user.id);
    },
    [startSession],
  );

  const logOut = useCallback(async () => {
    await api.logOut().catch(() => undefined); // log out locally even if the backend is down
    await clearSession();
  }, [clearSession]);

  // Betting closes at the start, so picks on games that began leave the slip.
  const applySchedule = useCallback((next: Schedule) => {
    setSchedule(next);
    setPolls(Object.fromEntries(next.polls.map((p) => [p.game_id, p])));
    setSlip((current) => {
      let changed = false;
      const open = current.flatMap((s) => {
        const game = next.games.find((g) => g.id === s.gameId);
        if (!game) {
          changed = true;
          return [];
        }
        // Keep the slip's team odds in step with the latest ones.
        const odds = s.ref.market === "prop" ? s.odds : s.ref.side === "home" ? game.homeOdds : game.awayOdds;
        if (odds === s.odds) return [s];
        changed = true;
        return [{ ...s, odds }];
      });
      return changed ? open : current;
    });
  }, []);

  const confirmAge = useCallback(async (birthDate: string) => setUser(await api.confirmAge(birthDate)), []);

  const deleteAccount = useCallback(
    async (password: string) => {
      await api.deleteAccount(password);
      await clearSession();
    },
    [clearSession],
  );

  // Puts freshly loaded data into state.
  const apply = useCallback((r: Loaded) => {
    if (r.ok) {
      setUser(r.user);
      setBets(r.bets);
      setTransactions(r.transactions);
      setGroupBets(r.groupBets);
      setUsers(r.users);
      applySchedule(r.schedule);
      setBackendError(null);
    } else if (r.loggedOut) {
      void clearSession();
    } else {
      setBackendError(backendDownMessage());
    }
    setLoading(false);
  }, [clearSession, applySchedule]);

  // Reloads after placing a bet, depositing, joining a group, etc.
  const refresh = useCallback(async () => {
    if (currentUserId) apply(await loadAll(currentUserId));
  }, [apply, currentUserId]);

  // Load after logging in. `cancelled` drops a slow response for a previous
  // user, so their data never shows up for the next person.
  useEffect(() => {
    if (!currentUserId) return;
    let cancelled = false;
    loadAll(currentUserId).then((r) => {
      if (!cancelled) apply(r);
    });
    return () => {
      cancelled = true;
    };
  }, [apply, currentUserId]);

  // Keep scores, odds and settled bets fresh while the app is open.
  useEffect(() => {
    if (!currentUserId) return;
    let cancelled = false;
    const timer = setInterval(() => {
      loadAll(currentUserId).then((r) => {
        if (!cancelled && (r.ok || r.loggedOut)) apply(r); // one missed update isn't worth an error
      });
    }, SCHEDULE_REFRESH_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [apply, currentUserId]);

  // One pick per game/prop: tapping the same pick removes it,
  // tapping the other side of the same game swaps it in.
  const toggleSelection = useCallback((s: Selection) => {
    setSlip((current) => {
      const same = current.find((x) => x.marketId === s.marketId);
      if (same?.id === s.id) return current.filter((x) => x.id !== s.id);
      return [...current.filter((x) => x.marketId !== s.marketId), s];
    });
  }, []);

  const removeSelection = useCallback((id: string) => {
    setSlip((current) => current.filter((x) => x.id !== id));
  }, []);

  const clearSlip = useCallback(() => setSlip([]), []);
  const isSelected = useCallback((id: string) => slip.some((x) => x.id === id), [slip]);
  const slipDecimalOdds = combineDecimalOdds(slip.map((x) => x.odds));

  const placeBet = useCallback(
    async (stake: number) => {
      const isParlay = slip.length > 1;
      const bet = await api
        .placeBet({
        user_id: currentUserId,
        game: slip.map((x) => x.game).join(" | "),
        sport: isParlay ? [...new Set(slip.map((x) => x.sport))].join(", ") : slip[0].sport,
        pick: slip.map((x) => x.label).join(" + "),
        amount: stake,
        odds: Number(slipDecimalOdds.toFixed(4)), // backend wants decimal odds
        picks: slip.map((x) => x.ref),
      })
        .catch(async (err) => {
          await refresh(); // the odds may have moved or a game started, so show the latest
          throw err;
        });
      setSlip([]);
      await refresh();
      return bet;
    },
    [slip, slipDecimalOdds, refresh, currentUserId],
  );

  const vote = useCallback(async (gameId: string, side: "home" | "away") => {
    const poll = await api.vote(gameId, side);
    setPolls((current) => ({ ...current, [gameId]: poll }));
  }, []);

  const settleBet = useCallback(
    async (betId: number, status: "won" | "lost") => {
      await api.settleBet(betId, status);
      await refresh();
    },
    [refresh],
  );

  const deposit = useCallback(
    async (amount: number) => {
      await api.deposit(currentUserId, amount);
      await refresh();
    },
    [refresh, currentUserId],
  );

  const withdraw = useCallback(
    async (amount: number) => {
      await api.withdraw(currentUserId, amount);
      await refresh();
    },
    [refresh, currentUserId],
  );

  // The backend makes the creator the first member and takes their buy-in.
  const createGroupBet = useCallback(
    async (group: NewGroupBet) => {
      const created = await api.createGroupBet({
        name: group.name,
        creator_id: currentUserId,
        game: group.game,
        sport: group.sport,
        pick: group.pick,
        odds: Number(americanToDecimal(group.americanOdds).toFixed(4)), // backend wants decimal odds
        buy_in: group.buyIn,
        picks: [group.ref],
      });
      await refresh();
      return created;
    },
    [refresh, currentUserId],
  );

  const joinGroupBet = useCallback(
    async (groupId: number) => {
      await api.joinGroupBet(groupId, currentUserId);
      await refresh();
    },
    [refresh, currentUserId],
  );

  const settleGroupBet = useCallback(
    async (groupId: number, status: "won" | "lost") => {
      await api.settleGroupBet(groupId, status);
      await refresh();
    },
    [refresh],
  );

  const value = useMemo<AppState>(
    () => ({
      currentUserId, authReady, logIn, signUp, logOut, confirmAge, deleteAccount, users,
      user, bets, transactions, groupBets, games, liveGames, polls, vote, backendError, loading, refresh,
      slip, toggleSelection, removeSelection, clearSlip, isSelected, slipDecimalOdds,
      placeBet, settleBet, deposit, withdraw,
      createGroupBet, joinGroupBet, settleGroupBet,
    }),
    [currentUserId, authReady, logIn, signUp, logOut, confirmAge, deleteAccount, users, user, bets, transactions, groupBets, games, liveGames, polls, vote, backendError,
     loading, refresh, slip, toggleSelection, removeSelection, clearSlip, isSelected,
     slipDecimalOdds, placeBet, settleBet, deposit, withdraw, createGroupBet, joinGroupBet,
     settleGroupBet],
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp(): AppState {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside <AppProvider>");
  return ctx;
}
