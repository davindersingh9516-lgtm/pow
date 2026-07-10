# PoRW Proof Spec v1 — attested capture protocol

> Wire-level contract between the worker app and the backend. Maps to threat-model
> defenses D2 (attestation), D3 (signed payloads), D4 (challenge nonce). The mobile
> capture flow MUST produce byte-identical canonical payloads (see §3).

## 1. Flow

```
worker app                                  backend
   |  POST /v1/tasks/{id}/capture-session     |
   |  {fingerprint, platform, device_pubkey}  |
   |------------------------------------------>  validates claim; pins device key;
   |  <- {session_id, challenge_nonce,        |  supersedes older sessions
   |      expires_at (15 min)}                |
   |                                          |
   |  [get Play Integrity / App Attest token  |
   |   WITH challenge_nonce; capture media]   |
   |                                          |
   |  POST /v1/media/upload {kind, data_b64}  |
   |------------------------------------------>  stores bytes, content-addressed by
   |  <- {storage_key, sha256}                |  server-computed sha256 (D5 needs
   |                                          |  real bytes to inspect)
   |  [sign payload_hash with device key —    |
   |   sha256 MUST equal the upload response] |
   |                                          |
   |  POST /v1/tasks/{id}/proof               |
   |  {capture_session_id, attestation_token, |
   |   lat, lng, captured_at, payload_hash,   |
   |   payload_signature, media[]}            |
   |------------------------------------------>  checks §4 in order; session burned
   |  <- proof (accepted | in_validation)     |  either way on attestation failure
```

## 2. Device identity

- `device_fingerprint`: sha256 hex of stable device identifiers (app-defined recipe).
- `device_pubkey`: base64 raw Ed25519 public key (32 bytes), generated in secure
  hardware where available. **Pinned on first use** — same fingerprint with a different
  key is rejected (403). Key rotation = support/admin flow, deliberately not self-serve.

## 3. Canonical payload & signature

```
canonical = challenge_nonce | captured_at_utc(YYYY-MM-DDTHH:MM:SSZ) |
            lat(6dp) | lng(6dp) | sorted(media_sha256...)     — joined with "|"
payload_hash      = sha256(ascii(canonical)) as lowercase hex
payload_signature = base64( Ed25519_sign(device_privkey, ascii(payload_hash)) )
```

Second-precision timestamps; lat/lng fixed to 6 decimal places; media hashes sorted so
order doesn't matter.

## 4. Server-side checks (in order, at submission)

| # | Check | On failure |
|---|---|---|
| 1 | Task claimed by caller, claim not expired, ≤1 retry | 409 |
| 2 | Session exists, matches (task, worker), ISSUED, not expired | 409/404 |
| 3 | Attestation token verifies AND binds session nonce (provider) | 409 · device→FAILED · **nonce burned** |
| 4 | `payload_hash` == recomputed canonical hash | 409 (tampered submission) |
| 5 | Signature verifies against pinned device key | 409 |
| 6 | Prechecks (D5): GPS geofence (+50m), media dedup vs history, impossible-travel vs worker's last proof, vision-LLM genAI-detect + task-match | flag → human review (never auto-reject) |

Rows 1–5 are protocol violations → hard reject. Row 6 is judgment → review queue.
`ai_only` tier auto-accepts (and pays) when every check passes.

## 5. Providers

- Production: Google Play Integrity (Android), Apple App Attest (iOS) — real
  server-side verifiers exist (`modules/attestation/providers/`), selected per
  platform when `attestation_provider=live`. ⚠️ Needs real credentials
  (service account / Apple Team ID) AND mobile-side native SDK integration
  before it fires end-to-end — see `docs/attestation-providers.md` for exactly
  what's real vs what's still needed.
- Development: `dev-stub` (JSON token `{"nonce": ..., "integrity": "pass"|"fail"}`),
  hard-blocked outside `app_env=dev`.

## 6. Red-team hooks (D9)

The scripted attack suite exercises rows 2–6: reused/expired sessions, wrong-nonce
tokens, integrity-fail tokens, tampered GPS/media after signing, wrong-key signatures,
duplicate media. Catch-rate per attack class is a pitch-deck KPI (`pitch/catch-rate.md`).

## 7. D5 pre-checks in detail

- **GPS geofence**: PostGIS `ST_DWithin` against the task's location + radius + a
  50m accuracy buffer.
- **Media dedup**: sha256/phash cross-checked against ALL historical
  `proof_media` rows, not just this task.
- **Impossible travel**: compares this proof's GPS to the SAME worker's most
  recent other proof; flags if implied speed exceeds
  `max_plausible_travel_kmh` (default 200 km/h). Substitutes for true
  cell-tower/Wi-Fi cross-checks, which need native mobile modules Expo's
  managed workflow doesn't expose.
- **Vision-LLM check**: one model call does BOTH genAI-image detection and
  task-brief matching (`modules/verification/ai_checks.py`). Needs the real
  media bytes — uploaded via `POST /v1/media/upload` — and, in production,
  `ANTHROPIC_API_KEY`. Fails closed (flags for review) on any error;
  `dev-stub` provider (default) always passes without a network call.
