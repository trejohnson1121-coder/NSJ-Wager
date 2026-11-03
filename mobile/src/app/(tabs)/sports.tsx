import { router } from "expo-router";
import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import { Card, OddsButton, Pill, Screen, styles as ui } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { formatStart, leaguesOf, playerProps } from "@/lib/data";
import { decimalToAmerican, formatAmerican } from "@/lib/odds";
import { colors } from "@/theme";

export default function SportsScreen() {
  const { toggleSelection, isSelected, slip, slipDecimalOdds, games } = useApp();
  const [tab, setTab] = useState<"games" | "props">("games");
  const [sport, setSport] = useState("All");

  const shownGames = games.filter((g) => sport === "All" || g.league === sport);

  // Shows how many picks are on the slip and jumps to it.
  const slipBar =
    slip.length > 0 ? (
      <Pressable style={styles.slipBar} onPress={() => router.navigate("/slip")}>
        <Text style={styles.slipBarText}>
          View Bet Slip ({slip.length}) · {formatAmerican(decimalToAmerican(slipDecimalOdds))}
        </Text>
      </Pressable>
    ) : undefined;

  return (
    <Screen footer={slipBar}>
      <View style={styles.tabs}>
        {(["games", "props"] as const).map((t) => (
          <Pressable key={t} onPress={() => setTab(t)} style={[styles.tab, tab === t && styles.tabActive]}>
            <Text style={[styles.tabText, tab === t && { color: colors.white }]}>
              {t === "games" ? "Games" : "Player Props"}
            </Text>
          </Pressable>
        ))}
      </View>

      {tab === "games" && (
        <>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.pills}>
            {leaguesOf(games).map((s) => (
              <Pill key={s} label={s} active={sport === s} onPress={() => setSport(s)} />
            ))}
          </ScrollView>

          {shownGames.map((g) => {
            const marketId = `game-${g.id}`;
            const gameName = `${g.awayTeam} vs. ${g.homeTeam}`;
            return (
              <Card key={g.id}>
                <View style={styles.gameHeader}>
                  <Text style={ui.label}>
                    {g.league} · {formatStart(g.startTime)}
                  </Text>
                  {g.isSample && <Text style={styles.sample}>Sample odds</Text>}
                </View>
                <Text style={styles.matchup}>{gameName}</Text>
                <View style={styles.oddsRow}>
                  {(["away", "home"] as const).map((side) => {
                    const team = side === "away" ? g.awayTeam : g.homeTeam;
                    const odds = side === "away" ? g.awayOdds : g.homeOdds;
                    const id = `${marketId}-${side}`;
                    return (
                      <OddsButton
                        key={side}
                        label={team}
                        odds={odds}
                        selected={isSelected(id)}
                        onPress={() =>
                          toggleSelection({ id, marketId, label: team, game: gameName, sport: g.league, odds })
                        }
                      />
                    );
                  })}
                </View>
                {!g.isSample && g.bookmaker && <Text style={styles.book}>Odds from {g.bookmaker}</Text>}
              </Card>
            );
          })}

          {shownGames.length === 0 && (
            <Card>
              <Text style={styles.matchup}>No games available</Text>
              <Text style={{ color: colors.muted }}>
                {sport === "All" ? "There are no upcoming games right now." : `There are no ${sport} games right now.`}
              </Text>
            </Card>
          )}
        </>
      )}

      {tab === "props" &&
        playerProps.map((p) => {
          const marketId = `prop-${p.id}`;
          return (
            <Card key={p.id}>
              <Text style={ui.label}>{p.league}</Text>
              <Text style={styles.matchup}>
                {p.player} — {p.stat}
              </Text>
              <Text style={{ color: colors.muted, marginBottom: 10 }}>
                {p.team} · Line {p.line}
              </Text>
              <View style={styles.oddsRow}>
                {(["Over", "Under"] as const).map((side) => {
                  const odds = side === "Over" ? p.overOdds : p.underOdds;
                  const id = `${marketId}-${side.toLowerCase()}`;
                  return (
                    <OddsButton
                      key={side}
                      label={`${side} ${p.line}`}
                      odds={odds}
                      selected={isSelected(id)}
                      onPress={() =>
                        toggleSelection({
                          id, marketId, odds, sport: p.league,
                          label: `${p.player} ${side} ${p.line} ${p.stat}`,
                          game: `${p.player} ${p.stat}`,
                        })
                      }
                    />
                  );
                })}
              </View>
            </Card>
          );
        })}
    </Screen>
  );
}

const styles = StyleSheet.create({
  tabs: {
    flexDirection: "row", backgroundColor: colors.primaryLight, borderRadius: 12,
    padding: 4, marginBottom: 12, alignSelf: "flex-start",
  },
  tab: { paddingVertical: 8, paddingHorizontal: 16, borderRadius: 8 },
  tabActive: { backgroundColor: colors.accent },
  tabText: { color: colors.primaryDark, fontWeight: "700" },
  pills: { gap: 8, paddingBottom: 12 },
  gameHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  sample: {
    fontSize: 11, fontWeight: "700", color: colors.muted, backgroundColor: "#F0F0F0",
    paddingVertical: 2, paddingHorizontal: 8, borderRadius: 999, overflow: "hidden",
  },
  book: { color: colors.muted, fontSize: 12, marginTop: 8 },
  matchup: { fontSize: 16, fontWeight: "800", color: colors.text, marginTop: 4, marginBottom: 10 },
  oddsRow: { flexDirection: "row", gap: 8 },
  slipBar: {
    position: "absolute", left: 16, right: 16, bottom: 16, backgroundColor: colors.primary,
    borderRadius: 12, paddingVertical: 14, alignItems: "center",
    shadowColor: "#000", shadowOpacity: 0.2, shadowRadius: 8, shadowOffset: { width: 0, height: 3 },
    elevation: 4,
  },
  slipBarText: { color: colors.white, fontWeight: "800", fontSize: 15 },
});
