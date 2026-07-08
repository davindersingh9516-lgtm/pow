# PoRW Worker App (Expo / React Native, TypeScript)

Phase 0: design tokens live in [theme/tokens.ts](theme/tokens.ts) — written BEFORE the Expo
shell so no feature code ever hardcodes style values (blueprint §7).

Expo init (run when starting mobile work):

```powershell
npx create-expo-app@latest . --template blank-typescript
```

Then wire `theme/tokens.ts` into the Tailwind/NativeWind preset before the first screen.

Non-negotiables (blueprint §7): dark default; guided full-screen proof-capture flow gets
30–40% of design effort; skeletons everywhere; 44px+ targets; FlashList for lists; reanimated
150–250ms ease-out motion; escrow + verification trail visible on every task.
