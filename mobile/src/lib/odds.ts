// Odds conversions (same as the web app's odds.ts).
//
// The UI shows American odds (-140, +120) because that's what US sportsbooks use.
// The backend stores DECIMAL odds (1.71, 2.20) and pays winners amount x odds,
// so always convert with americanToDecimal() before sending odds to the API.

/** -140 -> 1.714..., +120 -> 2.2 */
export function americanToDecimal(american: number): number {
  return american > 0 ? 1 + american / 100 : 1 + 100 / Math.abs(american);
}

/** 2.2 -> +120, 1.714... -> -140 */
export function decimalToAmerican(decimal: number): number {
  return decimal >= 2 ? (decimal - 1) * 100 : -100 / (decimal - 1);
}

/** -140 -> "-140", 120 -> "+120", 71.43 -> "+71" */
export function formatAmerican(american: number): string {
  const rounded = Math.round(american);
  return `${rounded > 0 ? "+" : ""}${rounded}`;
}

/** Multiplies decimal odds together for a parlay (a single pick is just its own odds). */
export function combineDecimalOdds(americanOdds: number[]): number {
  return americanOdds.reduce((total, odds) => total * americanToDecimal(odds), 1);
}

export function money(amount: number): string {
  return `$${amount.toFixed(2)}`;
}
