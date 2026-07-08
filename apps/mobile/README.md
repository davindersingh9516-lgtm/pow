# PoRW Worker App (Expo / React Native, TypeScript)

Initialized with `create-expo-app` (blank-typescript, Expo SDK 57). Design tokens live in
[theme/tokens.ts](theme/tokens.ts) — written BEFORE the shell so no feature code ever
hardcodes style values (blueprint §7). `App.tsx` already consumes them.

## Run

```powershell
# 1. Backend up + demo tasks seeded:
#    (backend)  uvicorn app.main:app   ·   python -m app.scripts.seed_demo
# 2. App:
npx expo start          # scan QR with Expo Go, or press "a" for Android emulator
```

Real device? Set your computer's LAN IP in [lib/config.ts](lib/config.ts).
Flow: feed → claim → guided capture (camera + GPS + on-device Ed25519 signing per
[docs/proof-spec.md](../../docs/proof-spec.md)) → verification result. Crypto interop
with the backend is checked by `node scripts/interop-check.mjs`.

## Non-negotiables (blueprint §7)

- Dark default; near-black surfaces, electric-green "verified" accent
- Guided full-screen proof-capture flow gets 30–40% of design effort
- Skeletons everywhere, never blank screens; designed empty/error states
- 44px+ touch targets, haptics, 60fps lists (FlashList)
- reanimated motion 150–250ms ease-out; celebrations on proof-accepted / payment-released
- Escrow status + verification trail visible on every task

Next (Phase 1): NativeWind + token preset, navigation shell, attested capture flow
(backend counterpart: `modules/attestation`).
