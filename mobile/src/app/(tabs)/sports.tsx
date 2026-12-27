import { router } from "expo-router";
import { useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import { Poll } from "@/components/insights";
import { GameOdds, LiveBadge, Score } from "@/components/games";
import { Button, Card, Pill, Screen, styles as ui } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { formatStart, gameName, leaguesOf } from "@/lib/data";
import { decimalToAmerican, formatAmerican } from "@/lib/odds";
import { colors } from "@/theme";

const openGame = (id: string) => router.push({ pathname: "/game/[id]", params: { id } });

export default function SportsScreen() {
  const { slip, slipDecimalOdds, games, liveGames, loading } = useApp();
  const [tab, setTab] = useState<"games" | "props">("games");
  const [sport, setSport] = useState("All");

  const leagues = leaguesOf([...liveGames, ...games]);
  const active = leagues.includes(sport) ? sport : "All"; // a league can run out of games
  const inSport = (g: { league: string }) => active === "All" || g.league === active;
  const shownLive = liveGames.filter(inSport);
  const shownGames = games.filter(inSport);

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

      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.pills}>
        {leagues.map((s) => (
          <Pill key={s} label={s} active={active === s} onPress={() => setSport(s)} />
        ))}
      </ScrollView>

      {tab === "games" && shownLive.length > 0 && (
        <>
          <Text style={styles.heading}>Live now</Text>
          {shownLive.map((g) => (
            <Card key={g.id}>
              <View style={styles.gameHeader}>
                <Text style={ui.label}>{g.league}</Text>
                <LiveBadge detail={g.statusDetail} />
              </View>
              <Score game={g} />
              <Poll game={g} />
              <View style={styles.more}>
                <Button kind="small" label="Players and stats" onPress={() => openGame(g.id)} />
              </View>
            </Card>
          ))}
          {shownGames.length > 0 && <Text style={styles.heading}>Upcoming</Text>}
        </>
      )}

      {tab === "props" && shownGames.length > 0 && (
        <Text style={styles.hint}>Pick a game to see its player odds.</Text>
      )}

      {shownGames.map((g) => (
        <Card key={g.id}>
          <Text style={ui.label}>
            {g.league} · {formatStart(g.startTime)}
          </Text>
          <Text style={styles.matchup}>{gameName(g)}</Text>
          {tab === "games" && <GameOdds game={g} />}
          {tab === "games" && <Poll game={g} />}
          <View style={tab === "games" && styles.more}>
            <Button
              kind="small"
              label={tab === "games" ? "Prediction, form and players" : "View player odds"}
              onPress={() => openGame(g.id)}
            />
          </View>
        </Card>
      ))}

      {shownGames.length === 0 && (tab === "props" || shownLive.length === 0) && (
        <Card>
          {loading ? (
            <ActivityIndicator color={colors.primary} />
          ) : (
            <>
              <Text style={styles.matchup}>No games right now</Text>
              <Text style={{ color: colors.muted }}>Pull down to check again.</Text>
            </>
          )}
        </Card>
      )}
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
  heading: { fontSize: 17, fontWeight: "800", color: colors.text, marginBottom: 10 },
  hint: { color: colors.muted, marginBottom: 12 },
  more: { marginTop: 12 },
  matchup: { fontSize: 16, fontWeight: "800", color: colors.text, marginTop: 4, marginBottom: 10 },
  slipBar: {
    position: "absolute", left: 16, right: 16, bottom: 16, backgroundColor: colors.primary,
    borderRadius: 12, paddingVertical: 14, alignItems: "center",
    shadowColor: "#000", shadowOpacity: 0.2, shadowRadius: 8, shadowOffset: { width: 0, height: 3 },
    elevation: 4,
  },
  slipBarText: { color: colors.white, fontWeight: "800", fontSize: 15 },
});
