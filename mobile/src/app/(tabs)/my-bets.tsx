import { StyleSheet, Text, View } from "react-native";

import { Button, Card, Screen, Title, styles as ui } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { decimalToAmerican, formatAmerican, money } from "@/lib/odds";
import { colors } from "@/theme";

const STATUS_COLORS = {
  pending: { bg: colors.primaryLight, fg: colors.primaryDark },
  won: { bg: colors.greenBg, fg: colors.green },
  lost: { bg: colors.redBg, fg: colors.accentDark },
  push: { bg: colors.primaryLight, fg: colors.primaryDark },
};

export default function MyBetsScreen() {
  const { bets, settleBet } = useApp();

  return (
    <Screen>
      <Title sub="Team bets settle on their own after the final score. Player picks are settled by hand.">My Bets</Title>

      {bets.length === 0 && (
        <Card>
          <Text style={{ color: colors.muted }}>{"You haven't placed any bets yet."}</Text>
        </Card>
      )}

      {[...bets].reverse().map((bet) => {
        const legs = bet.pick.split(" + ").length; // parlays are saved as "A + B"
        const status = STATUS_COLORS[bet.status];
        return (
          <Card key={bet.id}>
            <View style={styles.header}>
              <Text style={ui.label}>
                {legs > 1 ? `${legs}-Leg Parlay` : "Single"} · {bet.sport}
              </Text>
              <Text style={[styles.status, { backgroundColor: status.bg, color: status.fg }]}>
                {bet.status === "push" ? "refunded" : bet.status}
              </Text>
            </View>

            <Text style={styles.pick}>{bet.pick}</Text>
            <Text style={styles.game}>{bet.game}</Text>

            <View style={styles.stats}>
              <Stat label="Odds" value={formatAmerican(decimalToAmerican(bet.odds))} />
              <Stat label="Stake" value={money(bet.amount)} />
              <Stat
                label={bet.status === "pending" ? "To Win" : "Paid"}
                value={money(bet.status === "lost" ? 0 : bet.status === "push" ? bet.amount : bet.amount * bet.odds)}
              />
            </View>

            {/* Real bets settle themselves when the game ends. These test it without waiting.
                Only shown while developing (__DEV__): on the live site settling is admin-only. */}
            {__DEV__ && bet.status === "pending" && (
              <View style={styles.demo}>
                <Text style={{ color: colors.muted, fontSize: 12 }}>Demo:</Text>
                <Button kind="small" label="Mark Won" onPress={() => void settleBet(bet.id, "won")} />
                <Button kind="small" label="Mark Lost" onPress={() => void settleBet(bet.id, "lost")} />
              </View>
            )}
          </Card>
        );
      })}
    </Screen>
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
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  status: {
    fontSize: 12, fontWeight: "800", paddingVertical: 3, paddingHorizontal: 10,
    borderRadius: 999, overflow: "hidden", textTransform: "capitalize",
  },
  pick: { fontSize: 17, fontWeight: "800", marginTop: 8, color: colors.text },
  game: { color: colors.muted, fontSize: 13, marginTop: 2 },
  stats: {
    flexDirection: "row", borderTopWidth: 1, borderTopColor: colors.border,
    marginTop: 12, paddingTop: 12,
  },
  demo: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: 12 },
});
