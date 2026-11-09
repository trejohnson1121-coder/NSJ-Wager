// Remembers the log-in token between visits, so people stay signed in.
// Phone: the device's encrypted keychain (expo-secure-store).
// Website: the browser's localStorage (SecureStore doesn't run on the web).
import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";

const KEY = "nsj_wager_token";

export async function loadToken(): Promise<string | null> {
  try {
    if (Platform.OS === "web") return globalThis.localStorage?.getItem(KEY) ?? null;
    return await SecureStore.getItemAsync(KEY);
  } catch {
    return null; // e.g. private browsing blocks storage: just start logged out
  }
}

export async function saveToken(token: string | null): Promise<void> {
  try {
    if (Platform.OS === "web") {
      if (token) globalThis.localStorage?.setItem(KEY, token);
      else globalThis.localStorage?.removeItem(KEY);
    } else if (token) {
      await SecureStore.setItemAsync(KEY, token);
    } else {
      await SecureStore.deleteItemAsync(KEY);
    }
  } catch {
    // Not fatal: they'll just have to log in again next time.
  }
}
