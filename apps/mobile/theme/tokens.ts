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
  danger: "#FF5D5D",
  info: "#5B9DFF",
  escrow: "#B48BFF", // escrow-status surfaces get their own hue
} as const;

export const typography = {
  // Display face for numerals/hero stats; clean text face for everything else.
  // Font files land with Expo init; keep family names stable.
  display: { fontFamily: "ClashDisplay", weights: [500, 600, 700] },
  text: { fontFamily: "Inter", weights: [400, 500, 600] },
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
