// Things that help someone decide: the poll, our prediction, recent form and player trends.
import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { Card } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { api, type Insights, type PropTrend, type TeamForm } from "@/lib/api";
import { notStarted, type Game } from "@/lib/data";
import { colors } from "@/theme";

const nickname = (team: string) => (team === "Portland Trail Blazers" ? "Trail Blazers" : team.split(" ").pop());

/** "2026-12-23" -> "12/23", without shifting the day by time zone. */
const shortDate = (iso: string) => iso.slice(5).split("-").map(Number).join("/");

/** Two sides of a whole, e.g. 38% / 62%. */
function SplitBar({ away, home }: { away: number; home: number }) {
  return (
    <View style={styles.bar}>
      <View style={{ flex: away, backgroundColor: colors.primary }} />
      <View style={{ flex: home, backgroundColor: colors.accent }} />
    </View>
  );
}

/** "Who wins?" Tap a team to vote; tap the other to change it. Closes at the start. */
export function Poll({ game }: { game: Game }) {
  const { polls, vote } = useApp();
  const [error, setError] = useState<string | null>(null);
  const [voting, setVoting] = useState(false);
  const poll = polls[game.id];
  const total = poll ? poll.home + poll.away : 0;
  const open = notStarted(game);
  if (!open && total === 0) return null;

  // Results stay hidden until you vote, so the crowd doesn't sway you.
  const showResults = !open || !!poll?.mine;
  const awayShare = total ? Math.round((100 * poll.away) / total) : 0;

  const cast = async (side: "home" | "away") => {
    setVoting(true);
    setError(null);
    try {
      await vote(game.id, side);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Your vote didn't go through.");
    } finally {
      setVoting(false);
    }
  };

  return (
    <View style={styles.poll}>
      <View style={styles.between}>
        <Text style={styles.pollTitle}>Who wins?</Text>
        <Text style={styles.small}>
          {total} {total === 1 ? "vote" : "votes"}
        </Text>
      </View>
      <View style={styles.row}>
        {(["away", "home"] as const).map((side) => {
          const team = side === "away" ? game.awayTeam : game.homeTeam;
          const mine = poll?.mine === side;
          return (
            <Pressable
              key={side}
              disabled={!open || voting}
              onPress={() => void cast(side)}
              accessibilityRole="button"
              accessibilityLabel={`Vote for ${team}`}
              accessibilityState={{ selected: mine, disabled: !open }}
              style={[styles.vote, mine && styles.voteMine]}
            >
              <Text style={[styles.voteText, mine && { color: colors.primaryDark }]} numberOfLines={1}>
                {mine ? "✓ " : ""}
                {nickname(team)}
              </Text>
              {showResults && <Text style={styles.voteShare}>{side === "away" ? awayShare : 100 - awayShare}%</Text>}
            </Pressable>
          );
        })}
      </View>
      {showResults && <SplitBar away={awayShare} home={100 - awayShare} />}
      {error && <Text style={[styles.small, { color: colors.accentDark, marginTop: 6 }]}>{error}</Text>}
    </View>
  );
}

/** Our estimate of who wins, next to what the odds say, and each team's last five games. */
export function GameInsights({ game }: { game: Game }) {
  const [data, setData] = useState<Insights | null>(null);
  useEffect(() => {
    let cancelled = false;
    api.getInsights(game.id).then(
      (d) => !cancelled && setData(d),
      () => undefined, // extra information only, so stay quiet if it's missing
    );
    return () => {
      cancelled = true;
    };
  }, [game.id]);
  if (!data || data.teams.length === 0) return null;
  const p = data.prediction;
  const favorite = p && (p.home >= 50 ? game.homeTeam : game.awayTeam);

  return (
    <>
      {p && game.state === "pre" && (
        <>
          <Text style={styles.heading}>Prediction</Text>
          <Card>
            <Text style={styles.strong}>
              {Math.max(p.home, p.away) < 55
                ? "Too close to call"
                : `${favorite} favored, by about ${Math.max(1, Math.round(p.margin))}`}
            </Text>
            <View style={[styles.between, { marginTop: 10 }]}>
              <Text style={styles.chance}>{nickname(game.awayTeam)} {p.away}%</Text>
              <Text style={styles.chance}>{nickname(game.homeTeam)} {p.home}%</Text>
            </View>
            <SplitBar away={p.away} home={p.home} />
            {p.odds_home !== null && (
              <Text style={[styles.small, { marginTop: 8 }]}>
                The sportsbook odds say {nickname(game.awayTeam)} {100 - p.odds_home}%, {nickname(game.homeTeam)}{" "}
                {p.odds_home}%.
              </Text>
            )}
            <Text style={[styles.small, { marginTop: 4 }]}>
              An estimate from this season&apos;s scores and home advantage. It doesn&apos;t know about injuries, and it
              gets about 4 in 10 games wrong.
            </Text>
          </Card>
        </>
      )}
      <Text style={styles.heading}>Last five games</Text>
      {data.teams.map((t) => <Form key={t.side} form={t} />)}
    </>
  );
}

function Form({ form }: { form: TeamForm }) {
  return (
    <Card>
      <View style={styles.between}>
        <Text style={styles.strong}>{form.team}</Text>
        <Text style={styles.small}>{form.record}</Text>
      </View>
      <Text style={[styles.small, { marginBottom: 6 }]}>
        Averages {form.last5_scored} scored, {form.last5_allowed} allowed
      </Text>
      {form.last5.map((g) => (
        <View key={`${g.date}-${g.opponent}`} style={styles.past}>
          <Text style={[styles.result, { color: RESULT_COLORS[g.result] }]}>{g.result}</Text>
          <Text style={styles.pastText} numberOfLines={1}>
            {g.home ? "vs" : "at"} {g.opponent}
          </Text>
          <Text style={styles.small}>
            {g.score} · {shortDate(g.date)}
          </Text>
        </View>
      ))}
    </Card>
  );
}

const RESULT_COLORS = { W: colors.green, L: colors.accentDark, T: colors.muted };

/** Last five games against the line. Filled = went over it. */
export function Trend({ trend: t, line }: { trend: PropTrend; line: number }) {
  const count = t.last5.length;
  const lean =
    t.lean === "even"
      ? "Too close to call from stats"
      : t.lean && `Stats lean ${t.lean}: about ${t.projection}, line ${line}`;
  return (
    <View style={styles.trend}>
      <View style={styles.row}>
        {t.last5.map((g) => {
          const over = g.value > line;
          return (
            <View
              key={`${g.date}-${g.opponent}`}
              style={[styles.game, over && styles.gameOver]}
              accessibilityLabel={`${g.value} against ${g.opponent} on ${shortDate(g.date)}, ${over ? "over" : "not over"}`}
            >
              <Text style={[styles.gameValue, over && { color: colors.green }]}>{g.value}</Text>
              <Text style={styles.gameDate}>{shortDate(g.date)}</Text>
            </View>
          );
        })}
      </View>
      <Text style={styles.averages}>
        Last {count} avg {t.last5_avg} · Season avg {t.season_avg} · Over in {t.last5_over} of {count}
      </Text>
      {lean && <Text style={styles.lean}>{lean}</Text>}
    </View>
  );
}

/** The stats' licenses ask for this credit. */
export function StatsCredit() {
  return (
    <Text style={[styles.small, { textAlign: "center", marginTop: 4 }]}>
      Predictions are estimates, not promises. Stats: SportsDataverse (sportsdataverse.org) and nflverse, CC BY 4.0,
      adapted. Updated daily.
    </Text>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", gap: 8 },
  between: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  bar: { flexDirection: "row", height: 8, borderRadius: 4, overflow: "hidden", marginTop: 8, gap: 2 },
  small: { color: colors.muted, fontSize: 12 },
  strong: { color: colors.text, fontSize: 16, fontWeight: "800", flexShrink: 1 },
  chance: { color: colors.text, fontSize: 15, fontWeight: "700" },
  heading: { fontSize: 17, fontWeight: "800", color: colors.text, marginTop: 8, marginBottom: 10 },
  poll: { borderTopWidth: 1, borderTopColor: colors.border, marginTop: 14, paddingTop: 12 },
  pollTitle: { fontWeight: "800", color: colors.text, fontSize: 14, marginBottom: 8 },
  vote: {
    flex: 1, flexDirection: "row", justifyContent: "space-between", gap: 6, minHeight: 44, alignItems: "center",
    borderWidth: 1, borderColor: colors.border, borderRadius: 999, paddingHorizontal: 14,
  },
  voteMine: { backgroundColor: colors.primaryLight, borderColor: colors.primary },
  voteText: { flexShrink: 1, color: colors.text, fontWeight: "700", fontSize: 13 },
  voteShare: { color: colors.text, fontWeight: "800", fontSize: 13 },
  past: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 5 },
  result: { width: 16, fontWeight: "800" },
  pastText: { flex: 1, color: colors.text, fontSize: 14 },
  trend: { marginTop: 10, gap: 6 },
  game: { flex: 1, alignItems: "center", borderRadius: 8, paddingVertical: 6, backgroundColor: "#F4F4F4" },
  gameOver: { backgroundColor: colors.greenBg },
  gameValue: { fontWeight: "800", fontSize: 14, color: colors.text },
  gameDate: { fontSize: 11, color: colors.muted },
  averages: { color: colors.text, fontSize: 13 },
  lean: { color: colors.primaryDark, fontWeight: "700", fontSize: 13 },
});
