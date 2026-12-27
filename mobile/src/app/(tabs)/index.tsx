import { Link, router } from "expo-router";
import { StyleSheet, Text, View } from "react-native";

import { Button, Card, Screen, Title, styles as ui } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { money } from "@/lib/odds";
import { colors } from "@/theme";

export default function HomeScreen() {
  const { user, bets, logOut } = useApp();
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
          <Text style={styles.cardTitle}>Group Bets</Text>
          <Text style={styles.cardBody}>Pool a bet with friends.</Text>
          <Button kind="small" label="View Groups" onPress={() => router.navigate("/groups")} />
        </Card>
      </View>

      <Card>
        <Text style={styles.cardTitle}>Your account</Text>
        <Text style={styles.cardBody}>
          {user ? `Logged in as @${user.username}` : "Logged in"}
        </Text>
        <Button kind="secondary" label="Log out" onPress={() => void logOut()} />
        <View style={styles.links}>
          <Link href="/privacy" style={styles.link}>Privacy policy</Link>
          <Link href="/delete-account" style={styles.link}>Delete my account</Link>
        </View>
      </Card>
      <Text style={styles.disclaimer}>
        For adults 21 and older. Simulated money only: nothing here can be bought or cashed out. If betting stops being
        fun, call or text 1-800-MY-RESET (1-800-697-3738) for free, confidential help in the US.
      </Text>
    </Screen>
  );
}

const styles = StyleSheet.create({
  balanceCard: { backgroundColor: colors.navy },
  balance: { color: colors.white, fontSize: 40, fontWeight: "800", marginVertical: 4 },
  balanceNote: { color: "#CBB8E6", fontSize: 14 },
  row: { flexDirection: "row", gap: 12 },
  half: { flex: 1, gap: 8 },
  links: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", marginTop: 6 },
  link: { color: colors.primaryDark, textDecorationLine: "underline", paddingVertical: 12, fontSize: 14 },
  disclaimer: { color: colors.muted, fontSize: 12, textAlign: "center", paddingHorizontal: 8 },
  cardTitle: { fontSize: 17, fontWeight: "800", color: colors.text },
  cardBody: { color: colors.muted, fontSize: 13, marginBottom: 4 },
});
