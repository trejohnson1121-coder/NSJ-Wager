// Group bets: friends pool into one bet. Everyone pays the same buy-in, and if
// the pick wins, every member gets buy-in x odds back. All money moves through
// the backend's ledger (group_buy_in and group_payout rows).
import { useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";

import { Button, Card, OddsButton, Screen, Title, styles as ui } from "@/components/ui";
import type { GroupBet, Pick as PickRef } from "@/lib/api";
import { useApp, type NewGroupBet } from "@/lib/AppContext";
import { formatStart, type BettableGame } from "@/lib/data";
import { americanToDecimal, decimalToAmerican, formatAmerican, money } from "@/lib/odds";
import { colors } from "@/theme";

/** The side picked in the Create form. */
type Pick = { id: string; game: string; sport: string; team: string; odds: number; ref: PickRef };

const STATUS_COLORS = {
  pending: { bg: colors.primaryLight, fg: colors.primaryDark },
  won: { bg: colors.greenBg, fg: colors.green },
  lost: { bg: colors.redBg, fg: colors.accentDark },
  push: { bg: colors.primaryLight, fg: colors.primaryDark },
};

export default function GroupsScreen() {
  const { groupBets, users, currentUserId, user, games, createGroupBet, joinGroupBet, settleGroupBet } = useApp();
  const [creating, setCreating] = useState(false);
  // A message belongs to the user who caused it, so logging out and in as someone else hides it.
  const [message, setMessage] = useState<{ ok: boolean; text: string; userId: number } | null>(null);

  const nameOf = (id: number) =>
    id === currentUserId ? "You" : (users.find((u) => u.id === id)?.display_name ?? `User ${id}`);

  // Runs a backend action and shows its result (or the server's error) at the top.
  const run = async (action: () => Promise<unknown>, success: string) => {
    setMessage(null);
    try {
      await action();
      setMessage({ ok: true, text: success, userId: currentUserId });
    } catch (err) {
      setMessage({
        ok: false,
        text: err instanceof Error ? err.message : "Something went wrong.",
        userId: currentUserId,
      });
    }
  };

  return (
    <Screen>
      <Title sub="Pool a bet with friends. Everyone pays the same buy-in; a win pays each member buy-in x odds.">
        Group Bets
      </Title>

      {message && message.userId === currentUserId && (
        <View style={[styles.message, { backgroundColor: message.ok ? colors.greenBg : colors.redBg }]}>
          <Text style={{ color: message.ok ? colors.green : colors.accentDark, fontWeight: "700" }}>
            {message.text}
          </Text>
        </View>
      )}

      {creating ? (
        <CreateForm
          games={games}
          balance={user?.balance ?? 0}
          onCancel={() => setCreating(false)}
          onCreate={(group) =>
            run(async () => {
              await createGroupBet(group);
              setCreating(false);
            }, `Created "${group.name}". You're in for ${money(group.buyIn)}.`)
          }
        />
      ) : (
        <View style={{ marginBottom: 12 }}>
          <Button label="+ New Group Bet" onPress={() => setCreating(true)} />
        </View>
      )}

      {groupBets.length === 0 && (
        <Card>
          <Text style={{ color: colors.muted }}>No group bets yet. Start one above.</Text>
        </Card>
      )}

      {[...groupBets].reverse().map((g) => (
        <GroupCard
          key={g.id}
          group={g}
          isMember={g.members.includes(currentUserId)}
          memberNames={g.members.map(nameOf)}
          onJoin={() => run(() => joinGroupBet(g.id), `You joined "${g.name}" for ${money(g.buy_in)}.`)}
          onSettle={(status) =>
            run(
              () => settleGroupBet(g.id, status),
              status === "won"
                ? `"${g.name}" won! Each member was paid ${money(g.buy_in * g.odds)}.`
                : `"${g.name}" lost.`,
            )
          }
        />
      ))}
    </Screen>
  );
}

function GroupCard({
  group: g, isMember, memberNames, onJoin, onSettle,
}: {
  group: GroupBet;
  isMember: boolean;
  memberNames: string[];
  onJoin: () => void;
  onSettle: (status: "won" | "lost") => void;
}) {
  const status = STATUS_COLORS[g.status];
  const share = g.status === "push" ? g.buy_in : g.buy_in * g.odds; // what each member gets back if it wins
  return (
    <Card>
      <View style={styles.header}>
        <Text style={ui.label}>Group · {g.sport}</Text>
        <Text style={[styles.status, { backgroundColor: status.bg, color: status.fg }]}>
          {g.status === "push" ? "refunded" : g.status}
        </Text>
      </View>

      <Text style={styles.name}>{g.name}</Text>
      <Text style={styles.pick}>
        {g.pick} {formatAmerican(decimalToAmerican(g.odds))}
      </Text>
      <Text style={styles.game}>{g.game}</Text>

      <View style={styles.stats}>
        <Stat label="Buy-in" value={money(g.buy_in)} />
        <Stat label="Pot" value={money(g.total_amount)} />
        <Stat label={g.status === "pending" ? "Each wins" : "Each paid"} value={money(g.status === "lost" ? 0 : share)} />
      </View>

      <Text style={styles.membersLabel}>
        {g.members.length} {g.members.length === 1 ? "member" : "members"}
      </Text>
      <View style={styles.chips}>
        {memberNames.map((n, i) => (
          <Text key={`${n}-${i}`} style={[styles.chip, n === "You" && styles.chipYou]}>
            {n}
          </Text>
        ))}
      </View>

      {g.status === "pending" && (
        <View style={styles.actions}>
          {isMember ? (
            <Text style={styles.joined}>{"✓ You're in"}</Text>
          ) : (
            <View style={{ flex: 1 }}>
              <Button label={`Join for ${money(g.buy_in)}`} onPress={onJoin} />
            </View>
          )}
        </View>
      )}

      {/* Real group bets settle themselves when the game ends. These test it without waiting.
          Only shown while developing (__DEV__): on the live site settling is admin-only. */}
      {__DEV__ && g.status === "pending" && (
        <View style={styles.demo}>
          <Text style={{ color: colors.muted, fontSize: 12 }}>Demo:</Text>
          <Button kind="small" label="Mark Won" onPress={() => onSettle("won")} />
          <Button kind="small" label="Mark Lost" onPress={() => onSettle("lost")} />
        </View>
      )}
    </Card>
  );
}

function CreateForm({
  games, balance, onCancel, onCreate,
}: {
  games: BettableGame[];
  balance: number;
  onCancel: () => void;
  onCreate: (group: NewGroupBet) => void;
}) {
  const [name, setName] = useState("");
  const [pick, setPick] = useState<Pick | null>(null);
  const [buyIn, setBuyIn] = useState("10");
  const [error, setError] = useState<string | null>(null);

  const amount = Number(buyIn);
  const share = pick && amount > 0 ? amount * americanToDecimal(pick.odds) : 0;

  const submit = () => {
    if (!name.trim()) return setError("Give your group bet a name.");
    if (!pick) return setError("Pick a side.");
    if (!(amount > 0)) return setError("Enter a buy-in greater than $0.");
    if (amount > balance) return setError("You don't have enough simulated money for that buy-in.");
    setError(null);
    onCreate({
      name: name.trim(), game: pick.game, sport: pick.sport, pick: pick.team,
      americanOdds: pick.odds, buyIn: Number(amount.toFixed(2)), ref: pick.ref,
    });
  };

  return (
    <Card>
      <Text style={styles.formTitle}>New group bet</Text>

      <Text style={styles.inputLabel}>Name</Text>
      <TextInput
        value={name}
        onChangeText={(v) => {
          setName(v);
          setError(null);
        }}
        placeholder="e.g. Sunday squad"
        style={styles.input}
        accessibilityLabel="Group name"
      />

      <Text style={styles.inputLabel}>Pick a side</Text>
      {games.length === 0 && <Text style={styles.formGame}>No upcoming games right now.</Text>}
      {games.map((g) => {
        const gameName = `${g.awayTeam} vs. ${g.homeTeam}`;
        return (
          <View key={g.id} style={{ marginBottom: 10 }}>
            <Text style={styles.formGame}>
              {g.league} · {formatStart(g.startTime)} · {gameName}
            </Text>
            <View style={styles.oddsRow}>
              {(["away", "home"] as const).map((side) => {
                const team = side === "away" ? g.awayTeam : g.homeTeam;
                const odds = side === "away" ? g.awayOdds : g.homeOdds;
                const id = `game-${g.id}-${side}`;
                return (
                  <OddsButton
                    key={side}
                    label={team}
                    odds={odds}
                    selected={pick?.id === id}
                    onPress={() => {
                      setPick({ id, game: gameName, sport: g.league, team, odds, ref: { game_id: g.id, market: "moneyline", side } });
                      setError(null);
                    }}
                  />
                );
              })}
            </View>
          </View>
        );
      })}

      <Text style={styles.inputLabel}>Buy-in per member</Text>
      <TextInput
        value={buyIn}
        onChangeText={(v) => {
          setBuyIn(v);
          setError(null);
        }}
        placeholder="10.00"
        keyboardType="decimal-pad"
        style={styles.input}
        accessibilityLabel="Buy-in"
      />

      <Text style={styles.summary}>
        {pick
          ? `Each member pays ${money(amount > 0 ? amount : 0)} and wins ${money(share)} if ${pick.team} wins.`
          : "Pick a side to see the payout."}
      </Text>

      {error && <Text style={styles.error}>{error}</Text>}

      <View style={{ gap: 10, marginTop: 6 }}>
        <Button label="Create and Join" onPress={submit} />
        <Button kind="secondary" label="Cancel" onPress={onCancel} />
      </View>
    </Card>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <View style={{ flex: 1 }}>
      <Text style={{ color: colors.muted, fontSize: 12 }}>{label}</Text>
      <Text style={{ fontWeight: "800", fontSize: 17, color: colors.text }}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  message: { borderRadius: 10, padding: 12, marginBottom: 12 },
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  status: {
    fontSize: 12, fontWeight: "800", paddingVertical: 3, paddingHorizontal: 10,
    borderRadius: 999, overflow: "hidden", textTransform: "capitalize",
  },
  name: { fontSize: 18, fontWeight: "800", marginTop: 8, color: colors.text },
  pick: { fontSize: 15, fontWeight: "700", marginTop: 2, color: colors.primaryDark },
  game: { color: colors.muted, fontSize: 13, marginTop: 2 },
  stats: {
    flexDirection: "row", borderTopWidth: 1, borderTopColor: colors.border,
    marginTop: 12, paddingTop: 12,
  },
  membersLabel: { color: colors.muted, fontSize: 12, marginTop: 12, marginBottom: 6 },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  chip: {
    backgroundColor: "#F4F4F4", color: colors.text, fontSize: 13, fontWeight: "600",
    paddingVertical: 4, paddingHorizontal: 10, borderRadius: 999, overflow: "hidden",
  },
  chipYou: { backgroundColor: colors.primaryLight, color: colors.primaryDark },
  actions: { flexDirection: "row", marginTop: 14 },
  joined: { color: colors.green, fontWeight: "800", fontSize: 15 },
  demo: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: 12 },
  formTitle: { fontSize: 17, fontWeight: "800", color: colors.text, marginBottom: 4 },
  formGame: { fontSize: 12, color: colors.muted, marginBottom: 6 },
  oddsRow: { flexDirection: "row", gap: 8 },
  inputLabel: { fontWeight: "700", marginTop: 10, marginBottom: 6, color: colors.text },
  input: {
    borderWidth: 1, borderColor: "#CCCCCC", borderRadius: 8, padding: 12,
    fontSize: 16, backgroundColor: colors.white,
  },
  summary: { color: colors.text, marginTop: 10, fontSize: 14 },
  error: { color: colors.accentDark, fontWeight: "700", marginTop: 8 },
});
