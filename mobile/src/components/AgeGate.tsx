// Shown once to accounts made before the 21+ check existed.
import { Link } from "expo-router";
import { useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";

import { BirthDateInput, toIsoDate } from "@/components/BirthDateInput";
import { Button } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { card, colors } from "@/theme";

export function AgeGate() {
  const { confirmAge, logOut } = useApp();
  const [birthDate, setBirthDate] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    const iso = toIsoDate(birthDate);
    if (!iso) return setError("Enter your birth date as MM/DD/YYYY.");
    setBusy(true);
    setError(null);
    try {
      await confirmAge(iso);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      setBusy(false);
    }
  };

  return (
    <ScrollView style={{ backgroundColor: colors.navy }} contentContainerStyle={styles.content}>
      <View style={styles.card}>
        <Text style={styles.title}>Are you 21 or older?</Text>
        <Text style={styles.body}>
          NSJ Wager is now for adults 21 and up. Enter your birth date once to keep using your account. We check it, then
          throw it away.
        </Text>
        <BirthDateInput value={birthDate} onChange={setBirthDate} />
        {error && <Text style={styles.error}>{error}</Text>}
        <View style={{ gap: 10 }}>
          <Button label={busy ? "Checking..." : "Continue"} disabled={busy} onPress={() => void submit()} />
          <Button kind="secondary" label="Log out" onPress={() => void logOut()} />
        </View>
        <Link href="/delete-account" style={styles.link}>Delete my account</Link>
        <Link href="/privacy" style={styles.link}>Privacy policy</Link>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { flexGrow: 1, justifyContent: "center", padding: 20, maxWidth: 460, width: "100%", alignSelf: "center" },
  card: { ...card, padding: 20 },
  title: { fontSize: 22, fontWeight: "800", color: colors.text, marginBottom: 8 },
  body: { color: colors.muted, fontSize: 15, lineHeight: 21, marginBottom: 16 },
  error: { color: colors.accentDark, fontWeight: "700", marginBottom: 12 },
  link: { color: colors.primaryDark, textDecorationLine: "underline", textAlign: "center", paddingTop: 16 },
});
