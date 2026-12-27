import FontAwesome from "@expo/vector-icons/FontAwesome";
import { Redirect, Tabs } from "expo-router";
import type { ComponentProps } from "react";
import { ActivityIndicator, Text, View, type ColorValue } from "react-native";

import { AgeGate } from "@/components/AgeGate";
import { useApp } from "@/lib/AppContext";
import { money } from "@/lib/odds";
import { colors } from "@/theme";

type IconName = ComponentProps<typeof FontAwesome>["name"];

const icon = (name: IconName) => {
  const TabBarIcon = ({ color }: { color: ColorValue }) => (
    <FontAwesome name={name} size={22} color={typeof color === "string" ? color : colors.muted} />
  );
  return TabBarIcon;
};

function HeaderBalance() {
  const { user } = useApp();
  return (
    <Text style={{ color: colors.white, fontWeight: "700", marginRight: 16 }}>
      {user ? money(user.balance) : "—"}
    </Text>
  );
}

export default function TabsLayout() {
  const { slip, authReady, currentUserId, user } = useApp();

  // Checking for a saved log-in: show a spinner instead of flashing the login page.
  if (!authReady) {
    return (
      <View style={{ flex: 1, justifyContent: "center", backgroundColor: colors.navy }}>
        <ActivityIndicator color={colors.white} />
      </View>
    );
  }
  // Not logged in: every tab goes to the login page.
  if (!currentUserId) return <Redirect href="/login" />;

  // Accounts from before the 21+ check have to pass it once.
  if (user?.age_confirmed === false) return <AgeGate />;

  return (
    <Tabs
      screenOptions={{
        headerStyle: { backgroundColor: colors.navy },
        headerTintColor: colors.white,
        headerTitleStyle: { fontWeight: "800" },
        headerRight: () => <HeaderBalance />,
        tabBarActiveTintColor: colors.accent,
        tabBarInactiveTintColor: colors.muted,
        tabBarStyle: { backgroundColor: colors.white },
      }}
    >
      <Tabs.Screen name="index" options={{ title: "NSJ Wager", tabBarLabel: "Home", tabBarIcon: icon("home") }} />
      <Tabs.Screen name="sports" options={{ title: "Sports", tabBarIcon: icon("trophy") }} />
      <Tabs.Screen
        name="slip"
        options={{
          title: "Bet Slip",
          tabBarIcon: icon("ticket"),
          tabBarBadge: slip.length > 0 ? slip.length : undefined,
          tabBarBadgeStyle: { backgroundColor: colors.accent },
        }}
      />
      <Tabs.Screen name="my-bets" options={{ title: "My Bets", tabBarIcon: icon("list") }} />
      <Tabs.Screen name="groups" options={{ title: "Groups", tabBarIcon: icon("users") }} />
      <Tabs.Screen name="wallet" options={{ title: "Wallet", tabBarIcon: icon("credit-card") }} />
    </Tabs>
  );
}
