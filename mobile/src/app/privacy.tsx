// Public page: the app stores need a link to it, so it works without logging in.
// If what the app collects changes, change this page in the same pull request.
import { Stack } from "expo-router";
import { Linking, ScrollView, StyleSheet, Text } from "react-native";

import { colors } from "@/theme";

const UPDATED = "December 26, 2026";
const CONTACT_URL = "https://github.com/trejohnson1121-coder/NSJ-Wager/issues";

const SECTIONS: [string, string][] = [
  [
    "What we collect",
    "Your username, display name and password when you sign up. We store the password only as a scrambled hash, so nobody can read it.\n\nWhat you do in the app: bets, group bets, poll votes, and simulated deposits, withdrawals and balance.\n\nYour birth date is used once to check that you're 21 or older. We save that you passed and when, not the date.",
  ],
  [
    "What we don't collect",
    "Email, phone number, location, contacts, photos or payment details. The app has no ads or tracking tools, and it doesn't use real money.",
  ],
  [
    "Who can see it",
    "Other people who are logged in can see your username, your display name, and the group bets you create or join. Poll results show only totals. Your balance, wallet history and own bets are visible only to you and the team that runs the app.\n\nWe don't sell or share your information for advertising.",
  ],
  [
    "Services we use",
    "Railway runs our server and database, and Vercel hosts the website. Like most hosts, they may record technical details such as your IP address. Sports data comes from other companies, and we don't send them your information. If a player photo appears, your device loads it from ESPN, which can see your IP address.",
  ],
  [
    "On your device",
    "We save a log-in token so you stay signed in, for up to 30 days. Logging out removes it.",
  ],
  [
    "Keeping and deleting your information",
    "We keep your account until you delete it. To delete it, log in, go to Home, and choose Delete my account. That permanently removes your username, display name, password, log-ins and poll votes.\n\nPast bets and simulated transactions stay, labeled only \"Deleted user\", because friends' group bets depend on them. Names you gave to group bets also stay.",
  ],
  ["Age", "NSJ Wager is only for people 21 and older. If you think someone younger has an account, tell us and we'll remove it."],
  ["Changes", "If this policy changes, we'll update this page and the date at the top."],
];

export default function PrivacyScreen() {
  return (
    <>
      <Stack.Screen
        options={{
          headerShown: true, title: "Privacy policy", headerTintColor: colors.white,
          headerStyle: { backgroundColor: colors.navy },
        }}
      />
      <ScrollView style={{ backgroundColor: colors.white }} contentContainerStyle={styles.content}>
        <Text style={styles.title} accessibilityRole="header">NSJ Wager privacy policy</Text>
        <Text style={styles.updated}>Last updated {UPDATED}</Text>
        <Text style={styles.body}>
          NSJ Wager is a simulated sports betting app built by Joseph, Shamar and Navian as a
          senior project at Elizabeth City State University.
        </Text>
        {SECTIONS.map(([heading, body]) => (
          <Text key={heading} style={styles.body}>
            <Text style={styles.heading}>{heading + "\n"}</Text>
            {body}
          </Text>
        ))}
        <Text style={styles.body}>
          <Text style={styles.heading}>{"Contact\n"}</Text>
          Questions or requests:{" "}
          <Text style={styles.link} accessibilityRole="link" onPress={() => void Linking.openURL(CONTACT_URL)}>
            our GitHub page
          </Text>
          . Posts there are public, so don&apos;t include private information.
        </Text>
      </ScrollView>
    </>
  );
}

const styles = StyleSheet.create({
  content: { padding: 20, paddingBottom: 60, maxWidth: 680, width: "100%", alignSelf: "center" },
  title: { fontSize: 24, fontWeight: "800", color: colors.text },
  updated: { color: colors.muted, marginTop: 4, marginBottom: 16 },
  heading: { fontSize: 17, fontWeight: "800", lineHeight: 28 },
  body: { color: colors.text, fontSize: 15, lineHeight: 22, marginBottom: 18 },
  link: { color: colors.primaryDark, textDecorationLine: "underline" },
});
