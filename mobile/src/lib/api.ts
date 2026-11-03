// Talks to the NSJ Wager backend (backend/ folder, FastAPI).
// Start the backend so your phone can reach it (note --host 0.0.0.0):
//   cd backend && source venv/bin/activate && uvicorn main:app --reload --host 0.0.0.0 --port 8000
import Constants from "expo-constants";
import { Platform } from "react-native";

/**
 * Where the backend is.
 * A phone can't reach "localhost" on your Mac, so we reuse the address the phone
 * already uses to reach the Expo dev server (your Mac's Wi-Fi IP) and swap in port 8000.
 * To point somewhere else, set EXPO_PUBLIC_API_URL in a .env file in the mobile folder.
 */
function resolveApiUrl(): string {
  const fromEnv = process.env.EXPO_PUBLIC_API_URL;
  if (fromEnv) return fromEnv.replace(/\/$/, "");

  const hostUri = Constants.expoConfig?.hostUri; // e.g. "192.168.1.42:8081"
  if (hostUri) return `http://${hostUri.split(":")[0]}:8000`;

  if (Platform.OS === "web" && typeof window !== "undefined") {
    return `http://${window.location.hostname}:8000`;
  }
  return "http://localhost:8000";
}

export const API_URL = resolveApiUrl();

export type BetStatus = "pending" | "won" | "lost";

export interface User {
  id: number;
  username: string;
  display_name: string;
  balance: number;
}

export interface Bet {
  id: number;
  user_id: number;
  game: string;
  sport: string;
  pick: string;
  amount: number;
  odds: number; // decimal odds
  status: BetStatus;
}

/** A game from GET /games. Odds are American (e.g. -140); null means no odds yet. */
export interface ApiGame {
  id: string;
  league: string;
  sport_key: string;
  home_team: string;
  away_team: string;
  commence_time: string;
  home_odds: number | null;
  away_odds: number | null;
  bookmaker: string | null;
  odds_updated_at: string | null;
  completed: boolean;
  home_score: number | null;
  away_score: number | null;
  source: "live" | "sample";
}

export interface GroupBet {
  id: number;
  name: string;
  creator_id: number;
  game: string;
  sport: string;
  pick: string;
  odds: number;
  buy_in: number;
  members: number[];
  total_amount: number;
  status: BetStatus;
}

export type TransactionType =
  | "signup_bonus"
  | "deposit"
  | "withdrawal"
  | "bet_stake"
  | "bet_payout"
  | "group_buy_in"
  | "group_payout";

/** One ledger row. Negative amount = money left the balance. */
export interface Transaction {
  id: number;
  user_id: number;
  type: TransactionType;
  amount: number;
  bet_id: number | null;
  group_bet_id: number | null;
  note: string | null;
  created_at: string;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const detail = typeof err.detail === "string" ? err.detail : `Request failed: ${res.status}`;
    throw new Error(detail);
  }
  return res.json();
}

const post = <T,>(path: string, body: unknown) =>
  request<T>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  health: () => request<{ status: string }>("/health"),

  getUsers: () => request<User[]>("/users"),
  getUser: (id: number) => request<User>(`/users/${id}`),
  signUp: (username: string, displayName: string) =>
    post<User>("/users", { username, display_name: displayName }),

  // Wallet + ledger
  getTransactions: (userId: number) => request<Transaction[]>(`/users/${userId}/transactions`),
  deposit: (userId: number, amount: number) => post<User>(`/users/${userId}/deposit`, { amount }),
  withdraw: (userId: number, amount: number) => post<User>(`/users/${userId}/withdraw`, { amount }),

  // Bets — `odds` must be DECIMAL odds (e.g. 2.1), not American (-140). See odds.ts.
  getBets: (userId?: number) => request<Bet[]>(userId ? `/bets?user_id=${userId}` : "/bets"),
  placeBet: (bet: Omit<Bet, "id" | "status">) => post<Bet>("/bets", bet),
  settleBet: (betId: number, status: "won" | "lost") => post<Bet>(`/bets/${betId}/settle`, { status }),

  // Group bets
  // Games: real ones from the odds feed, or samples until an API key is set
  getGames: () => request<ApiGame[]>("/games"),

  getGroupBets: () => request<GroupBet[]>("/group-bets"),
  createGroupBet: (group: Omit<GroupBet, "id" | "members" | "total_amount" | "status">) =>
    post<GroupBet>("/group-bets", group),
  joinGroupBet: (groupId: number, userId: number) =>
    post<GroupBet>(`/group-bets/${groupId}/join`, { user_id: userId }),
  settleGroupBet: (groupId: number, status: "won" | "lost") =>
    post<GroupBet>(`/group-bets/${groupId}/settle`, { status }),
};
