/**
 * PoRW design tokens — single source of truth for the worker app.
 * Blueprint §7 rule: NO raw hex/font/duration values in feature code — import from here.
 * Bar: Linear / Phantom / Arc. Dark is the default theme; light is supported.
 */

export const palette = {
  // Surfaces — near-black, layered by elevation
  ink900: "#0A0B0D", // app background (dark default)
  ink800: "#111318", // card / sheet
  ink700: "#1A1D24", // elevated card, input fill
  ink600: "#262A33", // borders, dividers
  ink100: "#F6F7F9", // light-theme background

  // Text
  textPrimary: "#F2F4F8",
  textSecondary: "#9AA3B2",
  textMuted: "#5C6470",
  textOnAccent: "#04140A",

  // Brand — electric-green "verified" accent (trust surfaces, success moments)
  verified500: "#2BF07E",
  verified600: "#18D96A",
  verified900: "#0A3D22", // subtle fills / badges

  // Semantic
  warning: "#FFC24B",
  warning900: "#3D2E0A", // subtle fills / badges
  danger: "#FF5D5D",
  danger900: "#3D1414", // subtle fills / badges
  info: "#5B9DFF",
  escrow: "#B48BFF", // escrow-status surfaces get their own hue
  escrow900: "#2A1E45", // subtle fills / badges
} as const;

export const typography = {
  // Display face for numerals/hero stats (price, balance, payout) — Space Grotesk,
  // the crypto-native display face (Uniswap et al.), OFL-licensed via Google Fonts.
  // Clean text face for everything else — Inter, same license. React Native custom
  // fonts are one-weight-per-family-name (not fontFamily + fontWeight) — these are
  // the exact loaded names; see theme/useAppFonts.ts, which must load before any
  // screen renders text, or these fall back to the OS system font silently.
  display: {
    medium: "SpaceGrotesk_500Medium",
    semibold: "SpaceGrotesk_600SemiBold",
    bold: "SpaceGrotesk_700Bold",
  },
  text: {
    regular: "Inter_400Regular",
    medium: "Inter_500Medium",
    semibold: "Inter_600SemiBold",
  },
  size: { xs: 12, sm: 14, md: 16, lg: 20, xl: 24, hero: 34 },
  lineHeight: { tight: 1.15, normal: 1.4, relaxed: 1.6 },
} as const;

export const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 } as const;

export const radius = { sm: 8, md: 12, lg: 16, pill: 999 } as const;

export const motion = {
  // Blueprint §7: 150–250ms ease-out everywhere; celebrate proof-accepted + payment-released.
  fast: 150,
  base: 200,
  slow: 250,
  easing: "ease-out",
  celebration: 600, // confetti/checkmark moments only
} as const;

export const hitTarget = { min: 44 } as const; // px — accessibility floor, non-negotiable

// Translucent surfaces over the live camera feed (blueprint §7.4) — named here so
// no raw rgba() strings live in feature code.
export const overlay = {
  scrim: "rgba(10, 11, 13, 0.78)", // bottom sheet over the camera feed
  textShadow: "rgba(0, 0, 0, 0.8)", // legibility shadow for text over the camera feed
} as const;
