// Wallet: simulated deposits/withdrawals and the full transaction ledger.
// Every row below comes straight from the backend's ledger — the balance is their sum.
import { useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";

import { Button, Card, Screen, Title, styles as ui } from "@/components/ui";
import type { TransactionType } from "@/lib/api";
import { useApp } from "@/lib/AppContext";
import { money } from "@/lib/odds";
import { colors } from "@/theme";

const LABELS: Record<TransactionType, string> = {
  signup_bonus: "Sign-up bonus",
  deposit: "Deposit",
  withdrawal: "Withdrawal",
  bet_stake: "Bet placed",
  bet_payout: "Bet won",
  group_buy_in: "Group bet buy-in",
  group_payout: "Group bet won",
};

export default function WalletScreen() {
  const { user, transactions, deposit, withdraw } = useApp();
  const [amount, setAmount] = useState("");
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const run = async (kind: "deposit" | "withdraw") => {
    const value = Number(amount);
    if (!(value > 0)) return setMessage({ ok: false, text: "Enter an amount greater than $0." });
    try {
      await (kind === "deposit" ? deposit(value) : withdraw(value));
      setAmount("");
      setMessage({ ok: true, text: `${kind === "deposit" ? "Deposited" : "Withdrew"} ${money(value)} (simulated).` });
    } catch (err) {
      setMessage({ ok: false, text: err instanceof Error ? err.message : "Something went wrong." });
    }
  };

  return (
    <Screen>
      <Title sub="Simulated money only — no real payments.">Wallet</Title>

      <Card style={{ backgroundColor: colors.navy }}>
        <Text style={[ui.label, { color: "#CBB8E6" }]}>Balance</Text>
        <Text style={styles.balance}>{user ? money(user.balance) : "—"}</Text>
      </Card>

      <Card>
        <Text style={styles.section}>Add or withdraw</Text>
        <TextInput
          value={amount}
          onChangeText={setAmount}
          placeholder="Amount"
          keyboardType="decimal-pad"
          style={styles.input}
          accessibilityLabel="Amount"
        />
        <View style={styles.buttons}>
          <View style={{ flex: 1 }}>
            <Button label="Deposit" onPress={() => void run("deposit")} />
          </View>
          <View style={{ flex: 1 }}>
            <Button kind="secondary" label="Withdraw" onPress={() => void run("withdraw")} />
          </View>
        </View>
        {message && (
          <Text style={{ marginTop: 10, fontWeight: "700", color: message.ok ? colors.green : colors.accentDark }}>
            {message.text}
          </Text>
        )}
      </Card>

      <Card>
        <Text style={styles.section}>Transaction history</Text>
        {transactions.map((t) => (
          <View key={t.id} style={styles.tx}>
            <View style={{ flex: 1 }}>
              <Text style={styles.txType}>{t.note?.startsWith("Refund (") && t.type.endsWith("_payout") ? "Bet refunded" : LABELS[t.type]}</Text>
              <Text style={styles.txMeta} numberOfLines={1}>
                {[t.note, new Date(t.created_at).toLocaleDateString()].filter(Boolean).join(" · ")}
              </Text>
            </View>
            <Text style={[styles.txAmount, { color: t.amount > 0 ? colors.green : colors.text }]}>
              {t.amount > 0 ? "+" : "−"}
              {money(Math.abs(t.amount))}
            </Text>
          </View>
        ))}
      </Card>
    </Screen>
  );
}

const styles = StyleSheet.create({
  balance: { color: colors.white, fontSize: 36, fontWeight: "800", marginTop: 4 },
  section: { fontWeight: "800", fontSize: 16, marginBottom: 10, color: colors.text },
  input: {
    borderWidth: 1, borderColor: "#CCCCCC", borderRadius: 8, padding: 12,
    fontSize: 18, backgroundColor: colors.white, marginBottom: 10,
  },
  buttons: { flexDirection: "row", gap: 10 },
  tx: {
    flexDirection: "row", alignItems: "center", paddingVertical: 10,
    borderTopWidth: 1, borderTopColor: colors.border, gap: 10,
  },
  txType: { fontWeight: "700", color: colors.text },
  txMeta: { color: colors.muted, fontSize: 12, marginTop: 2 },
  txAmount: { fontWeight: "800", fontSize: 15 },
});
