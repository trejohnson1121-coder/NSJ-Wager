// Same colors as the web app's App.css, so both look like one product.
export const colors = {
  bg: "#F5F3F8",
  navy: "#24113F",
  primary: "#6B3FA0",
  primaryDark: "#4F2C78",
  primaryLight: "#EFE6F9",
  accent: "#FF4F8B",
  accentDark: "#E0316C",
  text: "#222222",
  muted: "#6B6B6B",
  border: "#E2DBEE",
  white: "#FFFFFF",
  green: "#1D7A3E",
  greenBg: "#E3F7EA",
  redBg: "#FDE8EE",
};

export const card = {
  backgroundColor: colors.white,
  borderRadius: 12,
  padding: 16,
  shadowColor: "#000",
  shadowOpacity: 0.06,
  shadowRadius: 8,
  shadowOffset: { width: 0, height: 2 },
  elevation: 2,
} as const;
