# Attestation providers — status (threat-model D2)

> Written 2026-07-10 after the D2 real-verifier build. Read this before assuming
> "Play Integrity / App Attest are done" — the server side is real; two external
> dependencies remain before either fires against a genuine device in production.

## What's real

- **Play Integrity (Android)** — `backend/app/modules/attestation/providers/play_integrity.py`.
  Real Google OAuth2 service-account JWT-bearer flow (PyJWT + httpx, no
  `google-auth` dependency), real call to the `decodeIntegrityToken` REST
  endpoint, real verdict parsing (`appRecognitionVerdict`,
  `deviceRecognitionVerdict`, nonce binding) against a configurable minimum bar.
  Unit-tested (`tests/test_play_integrity.py`) with the HTTP layer mocked — the
  parsing/policy logic is proven; a live call has NOT been exercised against a
  real Google Cloud project in this environment (none was available).
- **App Attest (iOS)** — `backend/app/modules/attestation/providers/app_attest.py`.
  Real CBOR parsing (`cbor2`), real X.509 certificate-chain verification, real
  nonce/rpIdHash/counter/AAGUID checks for the attestation (enrollment) phase,
  real ECDSA-P256 signature verification for the assertion (per-use) phase.
  Proven correct against a **synthetic** self-signed CA in
  `tests/test_app_attest_crypto.py` (7 tests: valid chain accepts, wrong root
  rejects, tampered nonce rejects, replayed counter rejects, wrong-key
  signature rejects). This does NOT prove correctness against a genuine
  Apple-issued certificate chain — nobody in this environment holds Apple's
  private key to mint one, and Apple's App Attest root CA PEM must be supplied
  as config (`APPLE_APP_ATTEST_ROOT_CA_PEM`), never hardcoded, to avoid a
  silent transcription error in a trust anchor.

Both verifiers select automatically by device platform
(`modules/attestation/verifier.py::get_verifier`) when
`ATTESTATION_PROVIDER=live`; `dev-stub` (default, hard-blocked outside
`APP_ENV=dev`) is what CI and local dev run against.

## What's still needed before this fires for real

1. **A Google Cloud project + service account** with the Play Integrity API
   enabled, linked to the app's real package name in Play Console. Set
   `GOOGLE_PLAY_PACKAGE_NAME` and `GOOGLE_SERVICE_ACCOUNT_JSON_PATH`.
2. **An Apple Developer account** (Team ID, Bundle ID) and the exact root CA
   PEM fetched from
   `https://www.apple.com/certificateauthority/Apple_App_Attestation_Root_CA.pem`.
   Set `APPLE_TEAM_ID`, `APPLE_BUNDLE_ID`, `APPLE_APP_ATTEST_ROOT_CA_PEM`.
3. **Mobile-side native SDK integration.** `apps/mobile` is an Expo
   managed-workflow app; neither Google's Play Integrity SDK nor Apple's
   `DCAppAttestService` are reachable from Expo's standard managed APIs — both
   need a native module (a config plugin + native code, or ejecting). Until
   that ships, the worker app sends the `dev-stub` JSON token shape
   (`{"provider":"dev-stub","nonce":...,"integrity":"pass"}`), which the server
   only accepts when `ATTESTATION_PROVIDER=dev-stub`. This is genuinely
   separate engineering work from the server-side verifiers above — budget it
   as its own task, not a config flip.

## Field-testing checklist (before flipping `ATTESTATION_PROVIDER=live`)

- [ ] Real Play Integrity token from a real Android device decodes successfully
- [ ] Real App Attest attestation object from a real iOS device verifies
      (enrollment)
- [ ] Real App Attest assertion from the same device verifies with an
      incrementing counter (per-use)
- [ ] Rooted/emulated test devices are actually rejected (not just
      self-reported failures, as the dev-stub red-team suite exercises)
