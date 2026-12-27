import { StyleSheet, TextInput } from "react-native";

import { colors } from "@/theme";

/** "03/09/1999" -> "1999-03-09", or null if it isn't a real past date. */
export function toIsoDate(text: string): string | null {
  const match = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(text);
  if (!match) return null;
  const [, month, day, year] = match;
  const date = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)));
  const real = date.getUTCMonth() === Number(month) - 1 && date.getUTCDate() === Number(day);
  return real && Number(year) >= 1900 && date.getTime() < Date.now() ? `${year}-${month}-${day}` : null;
}

/** Digits only; the slashes add themselves. */
function format(text: string): string {
  const digits = text.replace(/\D/g, "").slice(0, 8);
  return [digits.slice(0, 2), digits.slice(2, 4), digits.slice(4)].filter(Boolean).join("/");
}

export function BirthDateInput({ value, onChange }: { value: string; onChange: (text: string) => void }) {
  return (
    <TextInput
      value={value}
      onChangeText={(t) => onChange(format(t))}
      placeholder="MM/DD/YYYY"
      keyboardType="number-pad"
      autoComplete="birthdate-full"
      maxLength={10}
      style={styles.input}
      accessibilityLabel="Birth date, month, day and year"
    />
  );
}

const styles = StyleSheet.create({
  input: {
    borderWidth: 2, borderColor: colors.border, borderRadius: 10, paddingHorizontal: 12,
    paddingVertical: 12, fontSize: 16, color: colors.text, backgroundColor: colors.white, marginBottom: 14,
  },
});
