import { router } from "expo-router";
import { StyleSheet, Text, View } from "react-native";

import { Button, Card, Screen, Title, styles as ui } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { money } from "@/lib/odds";
import { colors } from "@/theme";

export default function HomeScreen() {
  const { user, bets } = useApp();
  const pending = bets.filter((b) => b.status === "pending").length;

  return (
    <Screen>
      <Title sub="A simulated sports betting experience using fake money.">
        {user ? `Welcome, ${user.display_name}` : "Welcome to NSJ Wager"}
      </Title>

      <Card style={styles.balanceCard}>
        <Text style={[ui.label, { color: "#CBB8E6" }]}>Balance</Text>
        <Text style={styles.balance}>{user ? money(user.balance) : "—"}</Text>
        <Text style={styles.balanceNote}>
          {pending} pending {pending === 1 ? "bet" : "bets"}
        </Text>
      </Card>

      <View style={styles.row}>
        <Card style={styles.half}>
          <Text style={styles.cardTitle}>Sports</Text>
          <Text style={styles.cardBody}>Browse games and player props.</Text>
          <Button kind="small" label="View Sports" onPress={() => router.navigate("/sports")} />
        </Card>
        <Card style={styles.half}>
          <Text style={styles.cardTitle}>My Bets</Text>
          <Text style={styles.cardBody}>Your betting history.</Text>
          <Button kind="small" label="View My Bets" onPress={() => router.navigate("/my-bets")} />
        </Card>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  balanceCard: { backgroundColor: colors.navy },
  balance: { color: colors.white, fontSize: 40, fontWeight: "800", marginVertical: 4 },
  balanceNote: { color: "#CBB8E6", fontSize: 14 },
  row: { flexDirection: "row", gap: 12 },
  half: { flex: 1, gap: 8 },
  cardTitle: { fontSize: 17, fontWeight: "800", color: colors.text },
  cardBody: { color: colors.muted, fontSize: 13, marginBottom: 4 },
});
