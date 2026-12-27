// Pieces for showing a game: the odds buttons and the live score.
import { StyleSheet, Text, View } from "react-native";

import { OddsButton } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { gameName, type BettableGame, type Game } from "@/lib/data";
import { colors } from "@/theme";

/** Tap a team to add it to the bet slip. */
export function GameOdds({ game }: { game: BettableGame }) {
  const { toggleSelection, isSelected } = useApp();
  const marketId = `game-${game.id}`;
  return (
    <>
      <View style={styles.row}>
        {(["away", "home"] as const).map((side) => {
          const team = side === "away" ? game.awayTeam : game.homeTeam;
          const odds = side === "away" ? game.awayOdds : game.homeOdds;
          const id = `${marketId}-${side}`;
          return (
            <OddsButton
              key={side}
              label={team}
              odds={odds}
              selected={isSelected(id)}
              onPress={() =>
                toggleSelection({
                  id, marketId, gameId: game.id, label: team, game: gameName(game), sport: game.league, odds,
                  ref: { game_id: game.id, market: "moneyline", side },
                })
              }
            />
          );
        })}
      </View>
      {game.bookmaker && <Text style={styles.book}>Odds from {game.bookmaker}</Text>}
    </>
  );
}

export function LiveBadge({ detail }: { detail: string | null }) {
  return (
    <View style={styles.live}>
      <View style={styles.dot} />
      <Text style={styles.liveText}>LIVE{detail ? ` · ${detail}` : ""}</Text>
    </View>
  );
}

/** Both teams with their scores, leader in bold. */
export function Score({ game }: { game: Game }) {
  const away = game.awayScore;
  const home = game.homeScore;
  const known = away !== null && home !== null;
  // Without a game clock the score can be a while old, so say when it's from.
  const asOf = known && game.state === "in" && !game.statusDetail && game.scoreTime ? new Date(game.scoreTime) : null;
  return (
    <View style={{ gap: 4, marginTop: 8 }}>
      {[
        { team: game.awayTeam, score: away, leads: known && away > home },
        { team: game.homeTeam, score: home, leads: known && home > away },
      ].map((r) => (
        <View key={r.team} style={styles.scoreRow}>
          <Text style={[styles.team, r.leads && styles.leads]} numberOfLines={1}>{r.team}</Text>
          <Text style={[styles.score, r.leads && styles.leads]}>{r.score ?? "–"}</Text>
        </View>
      ))}
      {!known && <Text style={styles.book}>Score not available yet</Text>}
      {asOf && (
        <Text style={styles.book}>
          Score as of {asOf.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}
        </Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", gap: 8 },
  book: { color: colors.muted, fontSize: 12, marginTop: 8 },
  live: { flexDirection: "row", alignItems: "center", gap: 6 },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.accentDark },
  liveText: { color: colors.accentDark, fontWeight: "800", fontSize: 12 },
  scoreRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 12 },
  team: { flexShrink: 1, fontSize: 16, fontWeight: "600", color: colors.text },
  score: { fontSize: 20, fontWeight: "600", color: colors.text, fontVariant: ["tabular-nums"] },
  leads: { fontWeight: "800" },
});
