import { router } from "expo-router";
import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";

import { Button, Card, Screen, Title } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { decimalToAmerican, formatAmerican, money } from "@/lib/odds";
import { colors } from "@/theme";

export default function SlipScreen() {
  const { slip, removeSelection, clearSlip, slipDecimalOdds, placeBet, user, backendError } = useApp();
  const [stake, setStake] = useState("");
  const [placing, setPlacing] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const stakeAmount = Number(stake);
  const payout = slip.length > 0 && stakeAmount > 0 ? stakeAmount * slipDecimalOdds : 0;
  const isParlay = slip.length > 1;

  const submit = async () => {
    setMessage(null);
    if (!(stakeAmount > 0)) return setMessage({ ok: false, text: "Enter a stake greater than $0." });
    if (user && stakeAmount > user.balance) {
      return setMessage({ ok: false, text: "You don't have enough simulated money." });
    }
    setPlacing(true);
    try {
      await placeBet(Number(stakeAmount.toFixed(2)));
      setStake("");
      setMessage({ ok: true, text: `${isParlay ? "Parlay" : "Bet"} placed! Potential payout ${money(payout)}.` });
    } catch (err) {
      setMessage({ ok: false, text: err instanceof Error ? err.message : "Bet failed." });
    } finally {
      setPlacing(false);
    }
  };

  return (
    <Screen>
      <Title>Bet Slip</Title>

      {message && (
        <View style={[styles.message, { backgroundColor: message.ok ? colors.greenBg : colors.redBg }]}>
          <Text style={{ color: message.ok ? colors.green : colors.accentDark, fontWeight: "700" }}>
            {message.text}
          </Text>
          {message.ok && (
            <Pressable onPress={() => router.navigate("/my-bets")}>
              <Text style={styles.link}>View My Bets →</Text>
            </Pressable>
          )}
        </View>
      )}

      {slip.length === 0 ? (
        <Card>
          <Text style={{ color: colors.muted, marginBottom: 12 }}>Tap any odds on the Sports tab to add a pick.</Text>
          <Button kind="small" label="Browse Sports" onPress={() => router.navigate("/sports")} />
        </Card>
      ) : (
        <Card>
          <Text style={styles.count}>
            {slip.length} {slip.length === 1 ? "Selection" : "Selections"}
          </Text>

          {slip.map((s) => (
            <View key={s.id} style={styles.pick}>
              <View style={{ flex: 1 }}>
                <Text style={styles.pickLabel}>{s.label}</Text>
                <Text style={styles.pickMeta}>
                  {s.game} · {formatAmerican(s.odds)}
                </Text>
              </View>
              <Pressable onPress={() => removeSelection(s.id)} accessibilityLabel={`Remove ${s.label}`} hitSlop={10}>
                <Text style={styles.remove}>×</Text>
              </Pressable>
            </View>
          ))}

          <View style={styles.line}>
            <Text style={styles.lineLabel}>{isParlay ? "Parlay odds" : "Odds"}</Text>
            <Text style={styles.lineValue}>{formatAmerican(decimalToAmerican(slipDecimalOdds))}</Text>
          </View>

          <Text style={styles.inputLabel}>Stake</Text>
          <TextInput
            value={stake}
            onChangeText={setStake}
            placeholder="0.00"
            keyboardType="decimal-pad"
            style={styles.input}
            accessibilityLabel="Stake"
          />

          <View style={styles.line}>
            <Text style={styles.lineLabel}>Potential payout</Text>
            <Text style={styles.payout}>{money(payout)}</Text>
          </View>

          <View style={{ gap: 10, marginTop: 8 }}>
            <Button
              label={placing ? "Placing..." : "Place Simulated Bet"}
              onPress={submit}
              disabled={placing || backendError !== null}
            />
            <Button kind="secondary" label="Clear Bet Slip" onPress={clearSlip} />
          </View>
        </Card>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  message: { borderRadius: 10, padding: 12, marginBottom: 12, gap: 6 },
  link: { color: colors.primaryDark, fontWeight: "700" },
  count: { fontWeight: "800", fontSize: 15, marginBottom: 10, color: colors.text },
  pick: {
    flexDirection: "row", alignItems: "center", backgroundColor: "#F4F4F4",
    borderRadius: 8, padding: 12, marginBottom: 8, gap: 10,
  },
  pickLabel: { fontWeight: "800", color: colors.text },
  pickMeta: { color: colors.muted, fontSize: 12, marginTop: 2 },
  remove: { fontSize: 22, color: colors.muted, paddingHorizontal: 4 },
  line: { flexDirection: "row", justifyContent: "space-between", marginVertical: 8 },
  lineLabel: { color: colors.muted, fontSize: 15 },
  lineValue: { fontWeight: "800", fontSize: 15, color: colors.text },
  payout: { fontWeight: "800", fontSize: 18, color: colors.text },
  inputLabel: { fontWeight: "700", marginTop: 8, marginBottom: 6, color: colors.text },
  input: {
    borderWidth: 1, borderColor: "#CCCCCC", borderRadius: 8, padding: 12,
    fontSize: 18, backgroundColor: colors.white,
  },
});
