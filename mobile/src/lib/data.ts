// Turns the backend's games into what the screens use. Everything here is real data
// from the backend (GET /games, GET /games/live). There are no built-in games or odds.
import type { ApiGame } from "./api";

/** A game as the screens use it. American odds, e.g. -140. */
export type Game = {
  id: string;
  league: string;
  awayTeam: string;
  homeTeam: string;
  awayOdds: number | null;
  homeOdds: number | null;
  startTime: string; // ISO 8601 UTC
  bookmaker: string | null;
  state: "pre" | "in" | "post";
  statusDetail: string | null; // e.g. "9:53 - 4th"
  awayScore: number | null;
  homeScore: number | null;
  scoreTime: string | null; // when the score was last updated
};

/** An upcoming game with odds on both teams, so it can be bet on. */
export type BettableGame = Game & { awayOdds: number; homeOdds: number };

export function toGame(g: ApiGame): Game {
  return {
    id: g.id,
    league: g.league,
    awayTeam: g.away_team,
    homeTeam: g.home_team,
    awayOdds: g.away_odds,
    homeOdds: g.home_odds,
    startTime: g.commence_time,
    bookmaker: g.bookmaker,
    // Backends from before live scores don't send these.
    state: g.state ?? "pre",
    statusDetail: g.status_detail ?? null,
    awayScore: g.away_score,
    homeScore: g.home_score,
    scoreTime: g.scores_updated_at ?? null,
  };
}

export const notStarted = (g: Game) => g.state === "pre" && new Date(g.startTime).getTime() > Date.now();

/** Betting closes the moment a game starts. */
export function isBettable(g: Game): g is BettableGame {
  return notStarted(g) && g.awayOdds !== null && g.homeOdds !== null;
}

export const gameName = (g: Game) => `${g.awayTeam} vs. ${g.homeTeam}`;

/** "Tue 7:30 PM" in the phone's own time zone. */
export function formatStart(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

/** Sport filter pills: "All" plus every league that has games right now. */
export function leaguesOf(games: Game[]): string[] {
  return ["All", ...Array.from(new Set(games.map((g) => g.league)))];
}
