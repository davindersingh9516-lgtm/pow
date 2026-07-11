# Demo-Readiness & Hardening Plan — consolidated from 4 reviews

> Source reviews (2026-07): adversarial VC/architect review of PROJECT-BLUEPRINT.md, backend deep
> review, frontend review, end-to-end integration trace. Every finding from all four is accounted
> for below — either scheduled in a phase or explicitly marked **DEFERRED (tracked)** with a reason.
> Goal: a live, one-command, 4-act investor demo (MCP task → attested proof → payment → fraud
> caught) for the Alliance DAO application (deadline 2026-07-22), on a codebase free of the bugs
> that would embarrass due diligence. Execute phases in order; check off items as resolved.

## Phase 0 — Critical security & correctness bugs (backend, fix regardless of demo)

- [x] **0.1 Path traversal / arbitrary file read via `storage_key`.** `LocalDiskStorage._path()`
  (`backend/app/modules/proofs/storage.py:29-33`) fails to block a Windows drive-letter absolute
  path (`"C:/…"`) — `Path(root) / "C:/x"` discards `root` entirely. A malicious `storage_key` in a
  proof submission makes the vision-check step read (and send to Anthropic) any local file.
  **Fix:** reject any key containing a drive letter, `:`, or resolving outside `root` (resolve +
  `is_relative_to` check).
- [x] **0.2 Server-side hash verification on submit.** `submit_proof` never confirms the
  client-claimed `sha256`/`phash` (`ProofMedia`) match the bytes actually stored at `storage_key`.
  A fraudster can replay old media with a freshly-invented hash and defeat `duplicate_media`
  entirely. **Fix:** in `proofs/service.py:submit_proof`, for each media item, read the stored
  bytes and recompute `sha256`; reject (`InvalidStateError`) on mismatch before creating the proof.
- [x] **0.3 Double-decision race → double-pay.** Two concurrent `POST /v1/review/proofs/{id}/decision`
  calls both pass the `status == IN_VALIDATION` check before either commits
  (`verification/router.py:112`, `verification/service.py:168-177`); `release_escrow` locks the
  escrow account but never checks it holds enough to cover the release, so escrow can go negative
  and the worker gets paid twice. **Fix:** row-lock the `Proof` (`SELECT … FOR UPDATE`) at the top
  of `decide_proof`, re-check status after acquiring the lock.
- [x] **0.4 Open admin self-registration.** `POST /v1/users` accepts `role: admin` with zero auth
  (`users/router.py:42-57`, `users/schemas.py`). **Fix:** gate admin-role creation to
  `settings.app_env == "dev"` (same convention already used for the dev faucet and dev-stub
  attestation) so the dashboard's dev self-provisioning keeps working, but this is impossible
  outside dev.
- [x] **0.5 Claim-relist / task-expiry lost-update race.** `relist_expired_claims` and
  `expire_open_tasks` (`tasks/service.py:114-157`) SELECT then unconditionally mutate — a claim or
  submission landing between SELECT and flush gets clobbered. **Fix:** convert both to
  status-guarded `UPDATE … WHERE status = X … RETURNING id` per row (same CAS pattern already used
  correctly in `claim_task`), only act on rows actually returned.
- [x] **0.6 Tamper-after-attestation doesn't burn the capture session.** A payload-hash mismatch or
  bad signature (`proofs/service.py:83-88`) leaves the capture session `ISSUED` — unlimited retry
  attempts within the 15-min TTL. **Fix:** burn the session (`SessionStatus.USED` + commit) on
  these failures too, mirroring the existing attestation-failure block just above.
- [x] **0.7 Tier-share math: float + recompute-drift on dispute reversal.** `release_escrow` and
  `dispute_refund` (`wallet/service.py`) each independently recompute
  `int(price_cents * TIER_WORKER_SHARE[tier])` — if the tier-share constants ever change between
  payout and a later clawback, the reversal moves the wrong amounts. **Fix:** switch to integer
  basis-points math (remove float from money entirely) AND have `dispute_refund` read the exact
  amounts from the original `ESCROW_RELEASE` transaction's ledger entries (store the split in
  `LedgerTransaction.meta`, already a JSONB column — no migration needed) instead of recomputing.
- [x] **0.8 Dispute-fee accounts ignore task currency.** `dispute_fee_charge`/`dispute_fee_refund`
  (`wallet/service.py:125-148`) default to USD regardless of `task.currency`. **Fix:** thread
  `task.currency` through from `disputes/service.py` call sites.

**Deferred (tracked, not a bug worth blocking on):** legit resubmission self-flagging as
`duplicate_media` (verification/service.py:44-48) — low real-world frequency since a genuine
retake naturally produces fresh camera bytes; revisit if it shows up in practice.

## Phase 1 — Backend demo wiring (the missing glue)

- [x] **1.1 Media GET endpoint.** Add `GET /v1/media/{sha256}` (party/admin-gated like
  `GET /v1/proofs/{id}`) serving bytes via `get_storage().read()` — unblocks photo display in both
  the review queue and the live map (frontend Phase 2 depends on this).
- [x] **1.2 Human-readable flag reasons.** Add a `flag_reasons: list[str]` summary to
  `run_prechecks` output (`verification/service.py`) — e.g. "GPS outside geofence (per §5)",
  "Duplicate of a previously submitted photo", "Implied travel speed 5300 km/h — impossible",
  "Vision check: image appears AI-generated". Dashboard Phase 2 renders this directly.
- [x] **1.3 One-command demo/spoof driver.** New `app/scripts/demo_flow.py`: drives the full happy
  path (register agent-poster → deposit → post task → worker registers/claims → attested proof →
  auto-pay or one-click-away review) AND a fraud beat (GPS-outside-geofence submission that lands
  flagged in the queue with a visible reason) against the **live** dev server — reusing
  `tests/proof_helpers.py`'s reference-client code. Reproducible on demand, no manual steps.
- [x] **1.4 Extend seed data.** `seed_demo.py`: ~20 tasks across all 5 categories, 3-4 named metro
  areas (not just jitter around one point), mixed tiers (some `ai_only` for instant-pay, most
  `single_validator`) so escrow-held/task-count tiles look like a real marketplace, not a toy.
- [x] **1.5 Demo config decisions** (documented in `backend/.env`, not code): `payout_hold_hours=0`
  in the demo env if showing a withdrawal; keep demo task prices ≤ $20 to stay under the KYB gate;
  decide stub-vs-live vision provider before rehearsal (`VISION_CHECK_PROVIDER=anthropic` only if
  rehearsed with a stable key — fails closed and adds latency, `dev-stub` is the safe default).

## Phase 2 — Dashboard demo wiring (`apps/dashboard`) ✅ DONE

- [x] **2.1 Photo thumbnails.** Added `GET /v1/proofs/{proof_id}/media/{media_id}` (Phase 1.1) +
  `components/AuthedImage.tsx` (fetches with the dev auth header, renders a blob: URL — an `<img
  src>` can't send custom headers). Used in the review queue cards and the map popups.
- [x] **2.2 Render flag reasons.** `review/page.tsx` `CheckRow` now also shows Travel-speed and
  Vision chips, and a new `FlagReasons` component renders the `flag_reasons` array as a banner.
- [x] **2.3 Fraud visual treatment.** Flagged cards get a red border/tint + a ⚑ marker; the queue
  sorts flagged-first (ties broken oldest-first); Overview's "Flagged by checks" tile pulses for
  2.5s when the count increases (tracked via a `useRef` + `useEffect` diff).
- [x] **2.4 Fix review-queue ordering bug.** The blind `.reverse()` is gone — superseded by the
  flagged-first/oldest-first sort in 2.3, which now matches the header copy.
- [x] **2.5 Map polish.** `Recenter` now `flyTo`s only when the newest proof id actually changes
  (tracked via ref); a new `useFreshIds` hook pulses newly-arrived pins (CSS keyframe in
  `globals.css`) for 2.5s; popups show the `AuthedImage` thumbnail.
- [x] **2.6 Skeleton loading states.** New `components/Skeleton.tsx`; `StatTile` grew a `loading`
  prop; Overview's table and the review queue show skeleton rows/cards before the first poll
  resolves; the map's dynamic-import fallback is a shimmer box instead of "Loading map…" text.

Verified: `tsc --noEmit` clean, `eslint` clean on all changed files, `next build` succeeds.

## Phase 3 — Mobile premium UI/UX (`apps/mobile`) ✅ DONE

- [x] **3.1 Load real fonts.** Installed `expo-font` + `@expo-google-fonts/inter` +
  `@expo-google-fonts/space-grotesk` (ClashDisplay isn't freely redistributable as an npm
  package — swapped for Space Grotesk, the same crypto-native display face used by Uniswap etc.,
  OFL-licensed). `theme/tokens.ts` typography now holds the exact loaded family-name constants;
  `theme/useAppFonts.ts` loads them; `App.tsx` gates all rendering on `fontsLoaded`. Every screen's
  `fontWeight` was replaced with the matching `fontFamily` token (verified: zero `fontWeight` /
  raw-hex left in any `.tsx`, grep-confirmed).
- [x] **3.2 Wallet screen.** New `screens/WalletScreen.tsx`: balance hero (animated count-up via
  new `lib/useCountUp.ts`), pending-escrow line, recent-activity list. Backed by a new
  `GET /v1/wallet/transactions` endpoint (`wallet/schemas.py TransactionOut`,
  `wallet/service.py list_recent_entries`, `wallet/router.py`) — this didn't exist before.
  Reachable by tapping the balance pill in the feed header.
- [x] **3.3 Celebration moment.** `ResultScreen.tsx`: `react-native-reanimated` spring pop-in on
  the hero icon + the new wallet balance counting up from zero on the instant-pay path.
- [x] **3.4 Capture overlay redesign.** `CaptureScreen.tsx`: corner-bracket viewfinder frame,
  challenge code as a prominent card ("Show this code if asked"), a 5-dot step-progress indicator
  synced to the existing phase strings, replacing plain text swaps.
- [x] **3.5 Physical-device API config.** `lib/config.ts` now reads `EXPO_PUBLIC_API_URL` (same
  convention as the dashboard's `NEXT_PUBLIC_PORW_API`) with the emulator defaults as fallback;
  `.env.example` documents it.
- [x] **3.6 FlashList over FlatList** in `FeedScreen.tsx` (`@shopify/flash-list` v2).
- [x] **3.7 Raw-hex cleanup.** All ad-hoc hex/rgba moved to `theme/tokens.ts`
  (`warning900`/`danger900`/`escrow900`/new `overlay` group) — `components/ui.tsx` and
  `CaptureScreen.tsx` now reference tokens only.

Verified: `tsc --noEmit` clean, `scripts/interop-check.mjs` still matches, `babel.config.js`
added for reanimated's worklets plugin (was missing entirely before).

## Phase 4 — Test & infra hygiene

- [x] **4.1 Fix test isolation bug.** Root cause: the `db` fixture's `TRUNCATE` and a mid-request
  `db.commit()` on the attestation-failure path could leave a transaction open past a test's end,
  which the next test's `TRUNCATE` then blocked on. Fixed in `tests/conftest.py`: TRUNCATE now
  runs on its own `AUTOCOMMIT`-isolated connection with a 5s `lock_timeout` (fails fast instead of
  hanging for minutes), and the fixture teardown calls `session.rollback()` before `session.close()`.
  Verified: 3 consecutive full-suite runs (97/97) + 3 consecutive targeted runs of the
  previously-flaky `test_attestation.py`/`test_disputes.py` (13/13) — all green.
- [x] **4.2 Re-run full suite + red-team report.** Final state: 97/97 passing, `ruff check` clean,
  red-team catch-rate 125/125 = 100% (0 false positives, `pitch/catch-rate.md` regenerated).
  `demo_flow.py` re-verified end-to-end on fresh server instances, plus direct smoke tests of the
  new media-serving and wallet-transactions endpoints.
- [ ] **4.3 Git remote — USER DECISION, not auto-done.** This repo has no git remote; CI has never
  actually run. Pushing to a GitHub repo (visibility, account, org) is the founder's call — flag
  for the founder to create a private repo and push when ready.

## Explicitly DEFERRED (tracked, correctly out of scope for the demo)

These came up in the reviews but are Phase-3+-of-the-blueprint work, not demo blockers — listed so
nothing is silently dropped:
- Real Play Integrity / App Attest field-testing against live Google/Apple infra (code exists,
  dev-stub is the honest and correct demo posture).
- Real perceptual/dHash computation server-side (needs a new imaging dependency; today's exact-hash
  dedup + Phase 0.2's server-side sha verification is enough for the demo's fraud act).
- Randomized *visual* capture challenge (gesture/overlay) beyond the cryptographic nonce (blueprint
  §5.4) — nice-to-have, not needed to demo the moat.
- Geo-disjoint staked validator network / 2-of-3 consensus (`modules/validators/` is an intentional
  Phase-3 stub per `main.py:50`).
- Liveness detection, encryption-at-rest for media, retention/deletion jobs, real payout rails
  (UPI/USDC) — all correctly scheduled at Phase 2-3 of PROJECT-BLUEPRINT.md, not code-now items.

---
*Update this file's checkboxes as items land. Cross-reference: PROJECT-BLUEPRINT.md §5/§6/§10.*
