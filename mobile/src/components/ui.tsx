// Small building blocks shared by the screens.
import type { ReactNode } from "react";
import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";

import { useApp } from "@/lib/AppContext";
import { formatAmerican } from "@/lib/odds";
import { card, colors } from "@/theme";

/** Scrollable page with pull-to-refresh and the backend warning on top. */
export function Screen({ children, footer }: { children: ReactNode; footer?: ReactNode }) {
  const { refresh, backendError } = useApp();
  return (
    <View style={styles.page}>
      <ScrollView
        contentContainerStyle={styles.content}
        refreshControl={<RefreshControl refreshing={false} onRefresh={refresh} />}
        keyboardShouldPersistTaps="handled"
      >
        {backendError && (
          <View style={styles.error}>
            <Text style={styles.errorText}>{backendError}</Text>
          </View>
        )}
        {children}
      </ScrollView>
      {footer}
    </View>
  );
}

export function Title({ children, sub }: { children: ReactNode; sub?: string }) {
  return (
    <View style={{ marginBottom: 14 }}>
      <Text style={styles.title}>{children}</Text>
      {sub && <Text style={styles.sub}>{sub}</Text>}
    </View>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: object }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

/** One side of a game or prop. Purple when it's on the bet slip. */
export function OddsButton({
  label, odds, selected, onPress,
}: { label: string; odds: number; selected: boolean; onPress: () => void }) {
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityState={{ selected }}
      style={({ pressed }) => [styles.odds, selected && styles.oddsSelected, pressed && { opacity: 0.8 }]}
    >
      <Text style={[styles.oddsLabel, selected && styles.white]} numberOfLines={1}>
        {label}
      </Text>
      <Text style={[styles.oddsValue, selected && styles.white]}>{formatAmerican(odds)}</Text>
    </Pressable>
  );
}

export function Button({
  label, onPress, kind = "primary", disabled,
}: { label: string; onPress: () => void; kind?: "primary" | "secondary" | "small"; disabled?: boolean }) {
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      accessibilityRole="button"
      style={({ pressed }) => [
        kind === "primary" && styles.btnPrimary,
        kind === "secondary" && styles.btnSecondary,
        kind === "small" && styles.btnSmall,
        disabled && { opacity: 0.5 },
        pressed && { opacity: 0.85 },
      ]}
    >
      <Text
        style={[
          kind === "primary" && styles.btnPrimaryText,
          kind === "secondary" && styles.btnSecondaryText,
          kind === "small" && styles.btnSmallText,
        ]}
      >
        {label}
      </Text>
    </Pressable>
  );
}

export function Pill({ label, active, onPress }: { label: string; active: boolean; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} style={[styles.pill, active && styles.pillActive]}>
      <Text style={[styles.pillText, active && styles.white]}>{label}</Text>
    </Pressable>
  );
}

export const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.bg },
  content: { padding: 16, paddingBottom: 110 },
  error: { backgroundColor: colors.redBg, borderRadius: 10, padding: 12, marginBottom: 14 },
  errorText: { color: colors.accentDark, fontWeight: "700", fontSize: 13 },
  title: { fontSize: 26, fontWeight: "800", color: colors.text },
  sub: { color: colors.muted, marginTop: 4, fontSize: 14 },
  card: { ...card, marginBottom: 12 },
  white: { color: colors.white },
  odds: {
    flex: 1, flexDirection: "row", justifyContent: "space-between", alignItems: "center",
    paddingVertical: 12, paddingHorizontal: 12, borderRadius: 8, borderWidth: 2,
    borderColor: colors.border, backgroundColor: "#F6F4FA", gap: 8,
  },
  oddsSelected: { backgroundColor: colors.primary, borderColor: colors.primaryDark },
  oddsLabel: { flexShrink: 1, fontSize: 13, color: colors.text },
  oddsValue: { fontWeight: "800", fontSize: 14, color: colors.text },
  btnPrimary: { backgroundColor: colors.accent, borderRadius: 10, paddingVertical: 14, alignItems: "center" },
  btnPrimaryText: { color: colors.white, fontWeight: "800", fontSize: 16 },
  btnSecondary: {
    borderWidth: 2, borderColor: colors.border, borderRadius: 10, paddingVertical: 12,
    alignItems: "center", backgroundColor: colors.white,
  },
  btnSecondaryText: { color: colors.muted, fontWeight: "700", fontSize: 15 },
  btnSmall: {
    borderWidth: 2, borderColor: colors.border, borderRadius: 8, paddingVertical: 6,
    paddingHorizontal: 12, backgroundColor: colors.white,
  },
  btnSmallText: { color: colors.primaryDark, fontWeight: "700", fontSize: 13 },
  pill: {
    paddingVertical: 8, paddingHorizontal: 14, borderRadius: 999, borderWidth: 2,
    borderColor: colors.primary, backgroundColor: colors.white,
  },
  pillActive: { backgroundColor: colors.accent, borderColor: colors.accentDark },
  pillText: { color: colors.primaryDark, fontWeight: "700", fontSize: 13 },
  label: { fontSize: 12, color: colors.muted, textTransform: "uppercase", letterSpacing: 0.5 },
});
