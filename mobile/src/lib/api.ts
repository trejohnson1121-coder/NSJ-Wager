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

export type BetStatus = "pending" | "won" | "lost" | "push"; // push = tie, stake returned

/** Exactly what was picked, so the backend can check the odds and settle the bet. */
export interface Pick {
  game_id: string;
  market: "moneyline" | "prop";
  side: "home" | "away" | "over" | "under";
  prop_id?: string;
}

export interface User {
  id: number;
  username: string;
  display_name: string;
  balance: number;
  age_confirmed?: boolean; // passed the 21+ check
}

/** What you can see about other people. */
export type PublicUser = Omit<User, "balance" | "age_confirmed">;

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
  state?: "pre" | "in" | "post"; // "in" = being played right now
  status_detail?: string | null; // e.g. "9:53 - 4th"
  scores_updated_at?: string | null;
}

export interface ApiPlayer {
  id: string;
  name: string;
  position: string | null;
  jersey: string | null;
  headshot: string | null;
  injury: string | null;
  stats: string | null; // e.g. "24 PTS, 12 REB, 6 AST, 32 MIN", once the game starts
}

export interface TeamPlayers {
  side: "away" | "home";
  team: string;
  players: ApiPlayer[];
}

/** How a player has done lately on the stat you can bet on. */
export interface PropTrend {
  last5: { date: string; opponent: string; value: number }[]; // newest first
  last5_avg: number;
  season_avg: number;
  games_played: number;
  last5_over: number;
  projection: number | null;
  lean: "over" | "under" | "even" | null;
}

export interface Poll {
  game_id: string;
  home: number;
  away: number;
  mine: "home" | "away" | null;
}

export interface TeamForm {
  side: "home" | "away";
  team: string;
  record: string;
  last5: { result: "W" | "L" | "T"; score: string; home: boolean; opponent: string; date: string }[];
  last5_scored: number;
  last5_allowed: number;
}

export interface Insights {
  teams: TeamForm[];
  /** Chances of winning, in percent. */
  prediction: { home: number; away: number; margin: number; odds_home: number | null } | null;
  through: string | null;
}

/** A real sportsbook over/under on one player. American odds. */
export interface PlayerProp {
  id: string;
  player: string;
  stat: string;
  line: number;
  over_odds: number;
  under_odds: number;
  bookmaker: string;
  trend?: PropTrend | null;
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

/** What sign-up and log-in return. */
export interface Session {
  token: string;
  user: User;
}

/** An error from the backend, with its HTTP status (401 = not logged in). */
export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

// The logged-in user's token. AppContext sets it; every request sends it.
let authToken: string | null = null;
export function setAuthToken(token: string | null) {
  authToken = token;
}

/** Turns FastAPI's error body into one readable sentence. */
function errorMessage(err: { detail?: unknown }, status: number): string {
  if (typeof err.detail === "string") return err.detail;
  // 422 validation errors come as a list, e.g. [{ loc: ["body", "password"], msg: "..." }]
  if (Array.isArray(err.detail) && err.detail[0]?.loc) {
    const field = String(err.detail[0].loc[err.detail[0].loc.length - 1]).replace("_", " ");
    if (field === "password") return "Password must be at least 8 characters.";
    if (field === "username") return "Username must be 3–20 letters, numbers or _ (no spaces).";
    if (field === "birth date") return "Enter your birth date as MM/DD/YYYY.";
    return `Check the ${field}.`;
  }
  return `Request failed: ${status}`;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
    },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new ApiError(errorMessage(err, res.status), res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

const post = <T,>(path: string, body: unknown) =>
  request<T>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  health: () => request<{ status: string }>("/health"),

  getUsers: () => request<PublicUser[]>("/users"),
  getUser: (id: number) => request<User>(`/users/${id}`),

  // Accounts
  signUp: (username: string, displayName: string, password: string, birthDate: string) =>
    post<Session>("/auth/signup", { username, display_name: displayName, password, birth_date: birthDate }),
  confirmAge: (birthDate: string) => post<User>("/auth/confirm-age", { birth_date: birthDate }),
  deleteAccount: (password: string) => post<void>("/auth/delete-account", { password }),
  logIn: (username: string, password: string) => post<Session>("/auth/login", { username, password }),
  logOut: () => post<void>("/auth/logout", {}),
  me: () => request<User>("/auth/me"),

  // Wallet + ledger
  getTransactions: (userId: number) => request<Transaction[]>(`/users/${userId}/transactions`),
  deposit: (userId: number, amount: number) => post<User>(`/users/${userId}/deposit`, { amount }),
  withdraw: (userId: number, amount: number) => post<User>(`/users/${userId}/withdraw`, { amount }),

  // Bets — `odds` must be DECIMAL odds (e.g. 2.1), not American (-140). See odds.ts.
  getBets: (userId?: number) => request<Bet[]>(userId ? `/bets?user_id=${userId}` : "/bets"),
  placeBet: (bet: Omit<Bet, "id" | "status"> & { picks: Pick[] }) => post<Bet>("/bets", bet),
  settleBet: (betId: number, status: "won" | "lost") => post<Bet>(`/bets/${betId}/settle`, { status }),

  // Games: real ones only
  getGames: () => request<ApiGame[]>("/games"),
  getLiveGames: () => request<ApiGame[]>("/games/live"),
  getGame: (id: string) => request<ApiGame>(`/games/${encodeURIComponent(id)}`),
  getPlayers: (id: string) => request<TeamPlayers[]>(`/games/${encodeURIComponent(id)}/players`),
  getProps: (id: string) =>
    request<{ props: PlayerProp[]; message: string | null }>(`/games/${encodeURIComponent(id)}/props`),

  getInsights: (id: string) => request<Insights>(`/games/${encodeURIComponent(id)}/insights`),

  // Polls
  getPolls: () => request<Poll[]>("/polls"),
  vote: (id: string, side: "home" | "away") => post<Poll>(`/games/${encodeURIComponent(id)}/vote`, { side }),

  // Group bets
  getGroupBets: () => request<GroupBet[]>("/group-bets"),
  createGroupBet: (group: Omit<GroupBet, "id" | "members" | "total_amount" | "status"> & { picks: Pick[] }) =>
    post<GroupBet>("/group-bets", group),
  joinGroupBet: (groupId: number, userId: number) =>
    post<GroupBet>(`/group-bets/${groupId}/join`, { user_id: userId }),
  settleGroupBet: (groupId: number, status: "won" | "lost") =>
    post<GroupBet>(`/group-bets/${groupId}/settle`, { status }),
};
