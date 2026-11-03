// App-wide state shared by every screen: the user, their bets, their ledger,
// group bets, and the bet slip. Screens call useApp() to read it or change it.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { API_URL, api, type Bet, type GroupBet, type Transaction, type User } from "./api";
import { toGames, type Game } from "./data";
import { americanToDecimal, combineDecimalOdds } from "./odds";

// There's no login yet, so the app acts as one of the test users from the
// backend: 1 = Joseph, 2 = Shamar, 3 = Navian. The demo switcher on the Home
// screen changes this, so a second person can join a group bet. Sign-up and
// log-in (issue #6) will replace it.
export const DEFAULT_USER_ID = 1;

/** One pick on the bet slip. */
export type Selection = {
  id: string; // unique pick, e.g. "game-1-away"
  marketId: string; // the game or prop it belongs to, e.g. "game-1"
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
};

type AppState = {
  currentUserId: number;
  setCurrentUserId: (id: number) => void;
  users: User[];
  user: User | null;
  bets: Bet[];
  transactions: Transaction[];
  groupBets: GroupBet[];
  games: Game[];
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

type Loaded =
  | {
      ok: true;
      user: User;
      bets: Bet[];
      transactions: Transaction[];
      groupBets: GroupBet[];
      users: User[];
      games: Game[];
    }
  | { ok: false };

/** Fetches everything the screens need for one user, in parallel. */
async function loadAll(userId: number): Promise<Loaded> {
  try {
    const [user, bets, transactions, groupBets, users, apiGames] = await Promise.all([
      api.getUser(userId),
      api.getBets(userId),
      api.getTransactions(userId),
      api.getGroupBets(),
      api.getUsers(),
      api.getGames(),
    ]);
    return { ok: true, user, bets, transactions, groupBets, users, games: toGames(apiGames) };
  } catch {
    return { ok: false };
  }
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [currentUserId, setUserId] = useState(DEFAULT_USER_ID);
  const [users, setUsers] = useState<User[]>([]);
  const [user, setUser] = useState<User | null>(null);
  const [bets, setBets] = useState<Bet[]>([]);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [groupBets, setGroupBets] = useState<GroupBet[]>([]);
  const [games, setGames] = useState<Game[]>([]);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [slip, setSlip] = useState<Selection[]>([]);

  // Puts freshly loaded data into state.
  const apply = useCallback((r: Loaded) => {
    if (r.ok) {
      setUser(r.user);
      setBets(r.bets);
      setTransactions(r.transactions);
      setGroupBets(r.groupBets);
      setUsers(r.users);
      setGames(r.games);
      setBackendError(null);
    } else {
      setBackendError(backendDownMessage());
    }
    setLoading(false);
  }, []);

  // Reloads after placing a bet, depositing, joining a group, etc.
  const refresh = useCallback(async () => apply(await loadAll(currentUserId)), [apply, currentUserId]);

  // Load when the app opens and whenever the (demo) user changes. `cancelled`
  // drops a slow response for the previous user, so their data never shows up
  // after switching.
  useEffect(() => {
    let cancelled = false;
    loadAll(currentUserId).then((r) => {
      if (!cancelled) apply(r);
    });
    return () => {
      cancelled = true;
    };
  }, [apply, currentUserId]);

  // Switching users (demo) starts a fresh bet slip, so one person's picks
  // never get placed as another person's bet.
  const setCurrentUserId = useCallback((id: number) => {
    setSlip([]);
    setUserId(id);
  }, []);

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
      const bet = await api.placeBet({
        user_id: currentUserId,
        game: slip.map((x) => x.game).join(" | "),
        sport: isParlay ? [...new Set(slip.map((x) => x.sport))].join(", ") : slip[0].sport,
        pick: slip.map((x) => x.label).join(" + "),
        amount: stake,
        odds: Number(slipDecimalOdds.toFixed(4)), // backend wants decimal odds
      });
      setSlip([]);
      await refresh();
      return bet;
    },
    [slip, slipDecimalOdds, refresh, currentUserId],
  );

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
      currentUserId, setCurrentUserId, users,
      user, bets, transactions, groupBets, games, backendError, loading, refresh,
      slip, toggleSelection, removeSelection, clearSlip, isSelected, slipDecimalOdds,
      placeBet, settleBet, deposit, withdraw,
      createGroupBet, joinGroupBet, settleGroupBet,
    }),
    [currentUserId, setCurrentUserId, users, user, bets, transactions, groupBets, games, backendError,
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
