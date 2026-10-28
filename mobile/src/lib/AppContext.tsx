// App-wide state shared by every screen: the user, their bets, their ledger,
// and the bet slip. Screens call useApp() to read it or change it.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { API_URL, api, type Bet, type Transaction, type User } from "./api";
import { combineDecimalOdds } from "./odds";

// There's no login yet, so the app acts as one of the test users from the
// backend: 1 = Joseph, 2 = Shamar, 3 = Navian.
export const CURRENT_USER_ID = 1;

/** One pick on the bet slip. */
export type Selection = {
  id: string; // unique pick, e.g. "game-1-away"
  marketId: string; // the game or prop it belongs to, e.g. "game-1"
  label: string; // what was picked, e.g. "Boston Celtics"
  game: string; // e.g. "Boston Celtics vs. Los Angeles Lakers"
  sport: string; // e.g. "NBA"
  odds: number; // American odds, e.g. -140
};

type AppState = {
  user: User | null;
  bets: Bet[];
  transactions: Transaction[];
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
};

const AppContext = createContext<AppState | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [bets, setBets] = useState<Bet[]>([]);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [slip, setSlip] = useState<Selection[]>([]);

  const refresh = useCallback(async () => {
    try {
      const [u, b, t] = await Promise.all([
        api.getUser(CURRENT_USER_ID),
        api.getBets(CURRENT_USER_ID),
        api.getTransactions(CURRENT_USER_ID),
      ]);
      setUser(u);
      setBets(b);
      setTransactions(t);
      setBackendError(null);
    } catch {
      setBackendError(
        `Can't reach the backend at ${API_URL}. Start it with: uvicorn main:app --reload --host 0.0.0.0 --port 8000`,
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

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
        user_id: CURRENT_USER_ID,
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
    [slip, slipDecimalOdds, refresh],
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
      await api.deposit(CURRENT_USER_ID, amount);
      await refresh();
    },
    [refresh],
  );

  const withdraw = useCallback(
    async (amount: number) => {
      await api.withdraw(CURRENT_USER_ID, amount);
      await refresh();
    },
    [refresh],
  );

  const value = useMemo<AppState>(
    () => ({
      user, bets, transactions, backendError, loading, refresh,
      slip, toggleSelection, removeSelection, clearSlip, isSelected, slipDecimalOdds,
      placeBet, settleBet, deposit, withdraw,
    }),
    [user, bets, transactions, backendError, loading, refresh, slip, toggleSelection,
     removeSelection, clearSlip, isSelected, slipDecimalOdds, placeBet, settleBet, deposit, withdraw],
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp(): AppState {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside <AppProvider>");
  return ctx;
}
