// Talks to the NSJ Wager backend (backend/ folder, FastAPI).
// Start the backend first:  cd backend && source venv/bin/activate && uvicorn main:app --reload --port 8000

const API_URL = "http://localhost:8000";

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
  odds: number;
  status: BetStatus;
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

/** A real upcoming game. American odds. */
export interface ApiGame {
  id: string;
  league: string;
  home_team: string;
  away_team: string;
  home_odds: number | null;
  away_odds: number | null;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail ?? `Request failed: ${res.status}`);
  }
  return res.json();
}

export const api = {
  health: () => request<{ status: string }>("/health"),

  getGames: () => request<ApiGame[]>("/games"),

  getUsers: () => request<User[]>("/users"),
  getUser: (id: number) => request<User>(`/users/${id}`),

  getBets: (userId?: number) =>
    request<Bet[]>(userId ? `/bets?user_id=${userId}` : "/bets"),
  // `odds` must be DECIMAL odds (e.g. 2.1), not American (-140). See odds.ts.
  placeBet: (bet: Omit<Bet, "id" | "status">) =>
    request<Bet>("/bets", { method: "POST", body: JSON.stringify(bet) }),
  settleBet: (betId: number, status: "won" | "lost") =>
    request<Bet>(`/bets/${betId}/settle`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),

  getGroupBets: () => request<GroupBet[]>("/group-bets"),
  createGroupBet: (
    group: Omit<GroupBet, "id" | "members" | "total_amount" | "status">
  ) => request<GroupBet>("/group-bets", { method: "POST", body: JSON.stringify(group) }),
  joinGroupBet: (groupId: number, userId: number) =>
    request<GroupBet>(`/group-bets/${groupId}/join`, {
      method: "POST",
      body: JSON.stringify({ user_id: userId }),
    }),
};
