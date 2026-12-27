# NSJ Wager — Mobile App (Expo)

The NSJ Wager phone app for iOS and Android, built with Expo SDK 58 and Expo Router.
It talks to the FastAPI backend in `../backend`.

## Run it on your phone

1. Install **Expo Go** from the App Store or Google Play.
2. Start the backend so your phone can reach it (note `--host 0.0.0.0`):
   ```
   cd backend
   source venv/bin/activate
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```
3. In a second terminal:
   ```
   cd mobile
   npm install        # first time only
   npx expo start
   ```
4. Scan the QR code with your phone's camera (iPhone) or the Expo Go app (Android).
   Your phone and computer must be on the **same Wi-Fi**.

The app finds the backend automatically: it uses your computer's Wi-Fi address (the same
one Expo uses) with port 8000. To point it somewhere else, create `mobile/.env` with:
```
EXPO_PUBLIC_API_URL=http://192.168.1.42:8000
```

Campus Wi-Fi often blocks phones from talking to laptops. If the app shows
"Can't reach the backend", try a phone hotspot or home Wi-Fi.

You can also press `w` in the Expo terminal to open the app in a web browser.

## Where things are

```
src/
├── app/                    every file here is a screen (Expo Router)
│   ├── _layout.tsx         wraps the app in shared state
│   ├── game/[id].tsx       one game: score, player odds, players
│   └── (tabs)/
│       ├── _layout.tsx     bottom tab bar + balance in the header
│       ├── index.tsx       Home
│       ├── sports.tsx      Games + Player Props
│       ├── slip.tsx        Bet Slip
│       ├── my-bets.tsx     Bet history (+ demo Won/Lost buttons)
│       ├── groups.tsx      Group bets: create, join, demo settle
│       └── wallet.tsx      Simulated deposit/withdraw + transaction ledger
├── components/ui.tsx       shared buttons, cards, odds buttons
├── lib/
│   ├── api.ts              every backend call
│   ├── AppContext.tsx      user, bets, ledger, group bets and bet slip shared by all screens
│   ├── odds.ts             American <-> decimal odds
│   └── data.ts             turns the backend's real games into what screens use
└── theme.ts                colors (same as the web app)
```

## Checks before you commit

```
npx tsc --noEmit     # type check
npm run lint         # lint (Expo's ESLint rules)
```

## Testing group bets with one phone

There's no log-in yet, so the Home screen has a **Playing as (demo)** switcher.
Create a group bet as Joseph, switch to Shamar, open Groups and tap **Join**,
then **Mark Won**: both wallets get the payout.

When adding a package, use `npx expo install <package>` (not `npm install`) so the
version matches Expo SDK 58.
