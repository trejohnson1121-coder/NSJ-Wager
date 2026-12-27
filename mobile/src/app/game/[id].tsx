// One game: live score or odds, sportsbook player odds, and every player on both teams.
import { Redirect, router, Stack, useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { ActivityIndicator, Image, StyleSheet, Text, View } from "react-native";

import { GameOdds, LiveBadge, Score } from "@/components/games";
import { GameInsights, Poll, StatsCredit, Trend } from "@/components/insights";
import { Button, Card, OddsButton, Pill, Screen, styles as ui } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { api, type ApiPlayer, type PlayerProp, type TeamPlayers } from "@/lib/api";
import { formatStart, gameName, isBettable, toGame, type Game } from "@/lib/data";
import { colors } from "@/theme";

const LIVE_REFRESH_MS = 60_000;
const text = (err: unknown) => (err instanceof Error ? err.message : "Something went wrong.");

export default function GameScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { authReady, currentUserId } = useApp();
  if (authReady && !currentUserId) return <Redirect href="/login" />;
  return (
    <>
      <Stack.Screen
        options={{
          headerShown: true, title: "Game", headerBackTitle: "Back", headerTintColor: colors.white,
          headerStyle: { backgroundColor: colors.navy },
        }}
      />
      {authReady ? <GameDetails key={id} id={id} /> : <ActivityIndicator style={{ marginTop: 40 }} />}
    </>
  );
}

function GameDetails({ id }: { id: string }) {
  const { slip } = useApp();
  const [game, setGame] = useState<Game | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [teams, setTeams] = useState<TeamPlayers[] | null>(null);
  const [teamsError, setTeamsError] = useState<string | null>(null);
  const [side, setSide] = useState<"away" | "home">("away");

  // Load the game and its players, then keep the score and stats fresh.
  useEffect(() => {
    let cancelled = false;
    const load = () => {
      api.getGame(id).then(
        (g) => {
          if (cancelled) return;
          setGame(toGame(g));
          setError(null);
        },
        (err) => !cancelled && setError(text(err)),
      );
      api.getPlayers(id).then(
        (t) => {
          if (cancelled) return;
          setTeams(t);
          setTeamsError(null);
        },
        (err) => !cancelled && setTeamsError(text(err)),
      );
    };
    load();
    const timer = setInterval(load, LIVE_REFRESH_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [id]);

  const shown = teams?.find((t) => t.side === side);

  return (
    <Screen
      footer={
        slip.length > 0 ? (
          <View style={styles.footer}>
            <Button label={`View Bet Slip (${slip.length})`} onPress={() => router.dismissTo("/slip")} />
          </View>
        ) : undefined
      }
    >
      {!game && (
        <Card>{error ? <Text style={styles.muted}>{error}</Text> : <ActivityIndicator color={colors.primary} />}</Card>
      )}

      {game && (
        <Card>
          {game.state === "in" ? (
            <LiveBadge detail={game.statusDetail} />
          ) : (
            <Text style={ui.label}>
              {game.league} · {game.state === "post" ? (game.statusDetail ?? "Final") : formatStart(game.startTime)}
            </Text>
          )}
          {game.state === "pre" ? <Text style={styles.matchup}>{gameName(game)}</Text> : <Score game={game} />}
          {isBettable(game) && <GameOdds game={game} />}
          {game.state !== "post" && <Poll game={game} />}
          {game.state === "in" && <Text style={[styles.muted, { marginTop: 10 }]}>Betting closed at the start.</Text>}
        </Card>
      )}

      {game && <GameInsights game={game} />}

      {game && isBettable(game) && <PropsList game={game} />}

      <Text style={styles.heading}>Players</Text>
      {teams && (
        <View style={styles.pills}>
          {teams.map((t) => (
            <Pill key={t.side} label={t.team} active={side === t.side} onPress={() => setSide(t.side)} />
          ))}
        </View>
      )}
      <Card>
        {!teams && !teamsError && <ActivityIndicator color={colors.primary} />}
        {!teams && teamsError && <Text style={styles.muted}>{teamsError}</Text>}
        {shown?.players.length === 0 && <Text style={styles.muted}>No players listed yet.</Text>}
        {shown?.players.map((p, i) => <PlayerRow key={p.id} player={p} first={i === 0} />)}
      </Card>
      <StatsCredit />
    </Screen>
  );
}

function PlayerRow({ player, first }: { player: ApiPlayer; first: boolean }) {
  const about = [player.position, player.jersey && `#${player.jersey}`].filter(Boolean).join(" · ");
  return (
    <View style={[styles.player, !first && styles.divider]}>
      {player.headshot ? (
        <Image source={{ uri: player.headshot }} style={styles.photo} accessibilityLabel={player.name} />
      ) : (
        <View style={[styles.photo, styles.initials]}>
          <Text style={styles.initialsText}>
            {player.name.split(" ").map((w) => w[0]).slice(0, 2).join("")}
          </Text>
        </View>
      )}
      <View style={{ flex: 1 }}>
        <Text style={styles.playerName}>{player.name}</Text>
        {about !== "" && <Text style={styles.small}>{about}</Text>}
        {player.stats && <Text style={styles.stats}>{player.stats}</Text>}
      </View>
      {player.injury && <Text style={styles.injury}>{player.injury}</Text>}
    </View>
  );
}

/** Real sportsbook over/unders. Shows why when there are none. */
function PropsList({ game }: { game: Game }) {
  const { toggleSelection, isSelected } = useApp();
  const [props, setProps] = useState<PlayerProp[] | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [stat, setStat] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api.getProps(game.id).then(
      (r) => {
        if (cancelled) return;
        setProps(r.props);
        setMessage(r.message);
      },
      (err) => {
        if (cancelled) return;
        setProps([]);
        setMessage(text(err));
      },
    );
    return () => {
      cancelled = true;
    };
  }, [game.id]);

  const stats = Array.from(new Set(props?.map((p) => p.stat)));
  const active = stat ?? stats[0];

  return (
    <>
      <Text style={styles.heading}>Player odds</Text>
      {stats.length > 1 && (
        <View style={styles.pills}>
          {stats.map((s) => <Pill key={s} label={s} active={s === active} onPress={() => setStat(s)} />)}
        </View>
      )}
      <Card>
        {!props && <ActivityIndicator color={colors.primary} />}
        {props?.length === 0 && <Text style={styles.muted}>{message ?? "No player odds yet."}</Text>}
        {props
          ?.filter((p) => p.stat === active)
          .map((p, i) => {
            const marketId = `prop-${game.id}-${p.id}`;
            return (
              <View key={p.id} style={[styles.prop, i > 0 && styles.divider]}>
                <Text style={styles.playerName}>{p.player}</Text>
                <Text style={[styles.small, { marginBottom: 8 }]}>
                  {p.stat} · {p.bookmaker}
                </Text>
                <View style={{ flexDirection: "row", gap: 8 }}>
                  {(["Over", "Under"] as const).map((overUnder) => {
                    const odds = overUnder === "Over" ? p.over_odds : p.under_odds;
                    const pickId = `${marketId}-${overUnder}`;
                    return (
                      <OddsButton
                        key={overUnder}
                        label={`${overUnder} ${p.line}`}
                        odds={odds}
                        selected={isSelected(pickId)}
                        onPress={() =>
                          toggleSelection({
                            id: pickId, marketId, gameId: game.id, sport: game.league, odds,
                            label: `${p.player} ${overUnder} ${p.line} ${p.stat}`, game: gameName(game),
                            ref: {
                              game_id: game.id, market: "prop", prop_id: p.id,
                              side: overUnder === "Over" ? "over" : "under",
                            },
                          })
                        }
                      />
                    );
                  })}
                </View>
                {p.trend && <Trend trend={p.trend} line={p.line} />}
              </View>
            );
          })}
      </Card>
    </>
  );
}

const styles = StyleSheet.create({
  matchup: { fontSize: 18, fontWeight: "800", color: colors.text, marginTop: 4, marginBottom: 12 },
  heading: { fontSize: 17, fontWeight: "800", color: colors.text, marginTop: 8, marginBottom: 10 },
  pills: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 12 },
  muted: { color: colors.muted, fontSize: 14 },
  small: { color: colors.muted, fontSize: 13 },
  player: { flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 10 },
  prop: { paddingVertical: 12 },
  divider: { borderTopWidth: 1, borderTopColor: colors.border },
  photo: { width: 44, height: 44, borderRadius: 22, backgroundColor: colors.primaryLight },
  initials: { alignItems: "center", justifyContent: "center" },
  initialsText: { color: colors.primaryDark, fontWeight: "800", fontSize: 14 },
  playerName: { fontSize: 15, fontWeight: "700", color: colors.text },
  stats: { color: colors.primaryDark, fontSize: 13, fontWeight: "600", marginTop: 2 },
  injury: { color: colors.accentDark, fontSize: 12, fontWeight: "700" },
  footer: { position: "absolute", left: 16, right: 16, bottom: 16 },
});
