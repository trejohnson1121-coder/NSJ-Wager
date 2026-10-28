// Sample games and player props (same as the web app).
// Shamar's live odds feed will replace these with real games from the backend.

export type Game = {
  id: number;
  league: string;
  awayTeam: string;
  homeTeam: string;
  awayOdds: number;
  homeOdds: number;
};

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

export const games: Game[] = [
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

export const SPORTS = ["All", "NBA", "NFL", "MLB", "Soccer"];
