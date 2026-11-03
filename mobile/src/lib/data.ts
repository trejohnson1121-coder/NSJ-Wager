// Games now come from the backend (GET /games): real games from the odds feed,
// or sample games until an API key is set. Player props are still sample data.
import type { ApiGame } from "./api";

/** A game as the screens use it. American odds, e.g. -140. */
export type Game = {
  id: string;
  league: string;
  awayTeam: string;
  homeTeam: string;
  awayOdds: number;
  homeOdds: number;
  startTime: string; // ISO 8601 UTC
  bookmaker: string | null;
  isSample: boolean;
};

/** Backend shape -> screen shape. Games without odds can't be bet on, so they're dropped. */
export function toGames(apiGames: ApiGame[]): Game[] {
  return apiGames
    .filter((g) => g.home_odds !== null && g.away_odds !== null)
    .map((g) => ({
      id: g.id,
      league: g.league,
      awayTeam: g.away_team,
      homeTeam: g.home_team,
      awayOdds: g.away_odds as number,
      homeOdds: g.home_odds as number,
      startTime: g.commence_time,
      bookmaker: g.bookmaker,
      isSample: g.source === "sample",
    }));
}

/** "Tue 7:30 PM" in the phone's own time zone. */
export function formatStart(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

export type PlayerProp = {
  id: number;
  league: string;
  player: string;
  team: string;
  stat: string;
  line: number;
  overOdds: number;
  underOdds: number;
};

export const playerProps: PlayerProp[] = [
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

/** Sport filter pills: "All" plus every league that has games right now. */
export function leaguesOf(games: Game[]): string[] {
  return ["All", ...Array.from(new Set(games.map((g) => g.league)))];
}
