import { Redirect, Stack } from "expo-router";
import { useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";

import { Button, Card, Screen, Title } from "@/components/ui";
import { useApp } from "@/lib/AppContext";
import { colors } from "@/theme";

export default function DeleteAccountScreen() {
  const { authReady, currentUserId, user, deleteAccount } = useApp();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (authReady && !currentUserId) return <Redirect href="/login" />;

  const submit = async () => {
    if (!password) return setError("Enter your password to confirm.");
    setBusy(true);
    setError(null);
    try {
      await deleteAccount(password); // logs out, so the Redirect above takes over
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      setBusy(false);
    }
  };

  return (
    <>
      <Stack.Screen
        options={{
          headerShown: true, title: "Delete account", headerTintColor: colors.white,
          headerStyle: { backgroundColor: colors.navy },
        }}
      />
      <Screen>
        <Title>Delete your account?</Title>
        <Card>
          <Text style={styles.body}>
            This permanently deletes {user ? `@${user.username}` : "your account"}: your username, display name, password,
            log-ins and poll votes. You&apos;ll lose your simulated balance, and it can&apos;t be undone.
          </Text>
          <Text style={styles.body}>
            Your past bets stay in our records as &quot;Deleted user&quot;, because friends&apos; group bets depend on them.
            Names you gave to group bets also stay.
          </Text>
          <Text style={styles.label}>Password</Text>
          <TextInput
            value={password}
            onChangeText={setPassword}
            secureTextEntry
            autoCapitalize="none"
            autoComplete="current-password"
            style={styles.input}
            accessibilityLabel="Password"
          />
          {error && <Text style={styles.error}>{error}</Text>}
          <View>
            <Button label={busy ? "Deleting..." : "Permanently delete account"} disabled={busy} onPress={() => void submit()} />
          </View>
        </Card>
      </Screen>
    </>
  );
}

const styles = StyleSheet.create({
  body: { color: colors.text, fontSize: 15, lineHeight: 21, marginBottom: 12 },
  label: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 6 },
  input: {
    borderWidth: 2, borderColor: colors.border, borderRadius: 10, padding: 12, fontSize: 16,
    color: colors.text, backgroundColor: colors.white, marginBottom: 14,
  },
  error: { color: colors.accentDark, fontWeight: "700", marginBottom: 12 },
});
