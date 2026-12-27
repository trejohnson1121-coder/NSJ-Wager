// Log in or create an account. Everyone who isn't logged in is sent here
// (see (tabs)/_layout.tsx), and logging in sends them on to Home.
import { Link, Redirect } from "expo-router";
import { useState } from "react";
import {
  ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View,
} from "react-native";

import { BirthDateInput, toIsoDate } from "@/components/BirthDateInput";
import { Button } from "@/components/ui";
import { API_URL } from "@/lib/api";
import { useApp } from "@/lib/AppContext";
import { card, colors } from "@/theme";

type Mode = "login" | "signup";

export default function LoginScreen() {
  const { currentUserId, authReady, logIn, signUp } = useApp();
  const [mode, setMode] = useState<Mode>("login");
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [birthDate, setBirthDate] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (authReady && currentUserId) return <Redirect href="/" />;

  const switchMode = (next: Mode) => {
    setMode(next);
    setError(null);
  };

  const submit = async () => {
    const name = username.trim();
    if (!name || !password) return setError("Enter your username and password.");
    if (mode === "signup" && !displayName.trim()) return setError("Enter the name people will see.");
    const isoDate = toIsoDate(birthDate);
    if (mode === "signup" && !isoDate) return setError("Enter your birth date as MM/DD/YYYY.");
    setBusy(true);
    setError(null);
    try {
      if (mode === "login") await logIn(name, password);
      else await signUp(name, displayName.trim(), password, isoDate ?? "");
      // Success: currentUserId is set, so the Redirect above takes them to Home.
    } catch (err) {
      setError(
        err instanceof TypeError // fetch itself failed: the backend isn't reachable
          ? `Can't reach the backend at ${API_URL}.`
          : err instanceof Error
            ? err.message
            : "Something went wrong.",
      );
    } finally {
      setBusy(false);
    }
  };

  const isSignup = mode === "signup";

  return (
    <KeyboardAvoidingView style={styles.page} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        <View style={styles.brand}>
          <Text style={styles.logo}>NSJ</Text>
          <Text style={styles.logoSub}>WAGER</Text>
          <Text style={styles.tagline}>Sports betting with simulated money only.</Text>
        </View>

        <View style={styles.card}>
          <View style={styles.tabs} accessibilityRole="tablist">
            {(["login", "signup"] as const).map((m) => (
              <Pressable
                key={m}
                onPress={() => switchMode(m)}
                accessibilityRole="tab"
                accessibilityState={{ selected: mode === m }}
                style={[styles.tab, mode === m && styles.tabActive]}
              >
                <Text style={[styles.tabText, mode === m && styles.tabTextActive]}>
                  {m === "login" ? "Log in" : "Create account"}
                </Text>
              </Pressable>
            ))}
          </View>

          <Text style={styles.label}>Username</Text>
          <TextInput
            value={username}
            onChangeText={setUsername}
            placeholder={isSignup ? "Letters, numbers or _" : "Your username"}
            autoCapitalize="none"
            autoCorrect={false}
            autoComplete="username"
            textContentType="username"
            style={styles.input}
            accessibilityLabel="Username"
          />

          {isSignup && (
            <>
              <Text style={styles.label}>Display name</Text>
              <TextInput
                value={displayName}
                onChangeText={setDisplayName}
                placeholder="What friends see, e.g. Joseph"
                autoComplete="name"
                textContentType="nickname"
                style={styles.input}
                accessibilityLabel="Display name"
              />
            </>
          )}

          <Text style={styles.label}>Password</Text>
          <TextInput
            value={password}
            onChangeText={setPassword}
            placeholder={isSignup ? "At least 8 characters" : "Your password"}
            secureTextEntry
            autoCapitalize="none"
            autoComplete={isSignup ? "new-password" : "current-password"}
            textContentType={isSignup ? "newPassword" : "password"}
            style={styles.input}
            accessibilityLabel="Password"
            onSubmitEditing={() => void submit()}
            returnKeyType="go"
          />

          {isSignup && (
            <>
              <Text style={styles.label}>Birth date</Text>
              <BirthDateInput value={birthDate} onChange={setBirthDate} />
              <Text style={[styles.note, { textAlign: "left", marginTop: -6, marginBottom: 14 }]}>
                You must be 21 or older. We check your birth date, then throw it away.
              </Text>
            </>
          )}

          {error && <Text style={styles.error}>{error}</Text>}

          <View style={{ marginTop: 6 }}>
            {busy ? (
              <ActivityIndicator color={colors.accent} style={{ paddingVertical: 14 }} />
            ) : (
              <Button label={isSignup ? "Create account" : "Log in"} onPress={() => void submit()} />
            )}
          </View>

          {isSignup && (
            <Text style={styles.note}>New accounts start with $100 in fake money. No real money, ever.</Text>
          )}
        </View>

        <Link href="/privacy" style={styles.privacy}>Privacy policy</Link>

        {/* Only while developing: the test users made by the backend. */}
        {__DEV__ && (
          <Text style={styles.devHint}>
            Dev: test users joseph, shamar and navian use the password nsjwager123
          </Text>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.navy },
  content: { flexGrow: 1, justifyContent: "center", padding: 20, maxWidth: 460, width: "100%", alignSelf: "center" },
  brand: { alignItems: "center", marginBottom: 24 },
  logo: { color: colors.white, fontSize: 56, fontWeight: "900", letterSpacing: 2 },
  logoSub: { color: colors.accent, fontSize: 18, fontWeight: "800", letterSpacing: 6, marginTop: -6 },
  tagline: { color: "#CBB8E6", marginTop: 10, fontSize: 14 },
  card: { ...card, padding: 20 },
  tabs: { flexDirection: "row", backgroundColor: colors.primaryLight, borderRadius: 10, padding: 4, marginBottom: 16 },
  tab: { flex: 1, paddingVertical: 10, borderRadius: 8, alignItems: "center" },
  tabActive: { backgroundColor: colors.white },
  tabText: { color: colors.primaryDark, fontWeight: "700" },
  tabTextActive: { color: colors.text },
  label: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 6 },
  input: {
    borderWidth: 2, borderColor: colors.border, borderRadius: 10, paddingHorizontal: 12,
    paddingVertical: 12, fontSize: 16, color: colors.text, backgroundColor: colors.white, marginBottom: 14,
  },
  error: { color: colors.accentDark, fontWeight: "700", marginBottom: 10 },
  note: { color: colors.muted, fontSize: 12, textAlign: "center", marginTop: 12 },
  privacy: { color: colors.white, textDecorationLine: "underline", textAlign: "center", padding: 16 },
  devHint: { color: "#CBB8E6", fontSize: 12, textAlign: "center", marginTop: 16 },
});
