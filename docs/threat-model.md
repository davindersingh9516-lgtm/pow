# PoRW Threat Model v1

> Written BEFORE proof-spec v2 and before any feature code, per PROJECT-BLUEPRINT.md §5.
> The anti-fraud pipeline IS the company. Every proof-related feature must reference the
> threat IDs below (T1–T6) in its design doc / PR description.

**Status:** Draft v1 — 2026-07-08. Review gate: founder + (later) security advisor sign-off.

---

## 1. Scope

What we defend: the integrity of an **attested proof** — the claim that *a specific verified
human was physically at a specific place at a specific time and captured genuine media of a
specific real-world subject*.

Out of scope (v1): payment-rail attacks, smart-contract security (no contracts until Phase 4),
DDoS/availability, insider threat (single-founder phase).

## 2. Attacker profiles

| Profile | Capability | Motivation |
|---|---|---|
| A. Casual cheater | Stock phone, gallery photos, screenshots | Earn without doing the task |
| B. Motivated fraud farm | Rooted devices, emulators, GPS spoofers, genAI tooling, dozens of SIMs/accounts | Scale fraudulent earnings |
| C. Colluding ring | Workers + validators coordinating (same metro / referral graph) | Approve each other's fake proofs |
| D. Adversarial poster | Posts tasks designed to extract worker PII / unsafe tasks | Harm workers, harvest data |

## 3. Ranked threats

### T1 — GenAI-generated imagery (severity: CRITICAL)
Attacker generates a photorealistic image of the task subject (shelf, storefront, address)
instead of visiting. 2026 image models make naive detection unreliable.

**Defenses:**
- D4 randomized capture challenges: per-task nonce (overlay gesture, code card, "pan left
  slowly" video) makes pre-generation useless — the challenge is unknown until capture starts.
- D1 in-app capture only (no gallery upload path at all).
- D5 genAI-detection model pass + vision-LLM task-match scoring.
- D3 signed capture payload binds media hash to attested session.

**Residual risk:** real-time genAI injection into camera stream on compromised device → covered
by T2 defenses. **Metric:** red-team catch-rate on genAI submissions (target >95%).

### T2 — Camera injection / virtual cameras (severity: CRITICAL)
Rooted/jailbroken device or emulator feeds fabricated frames to the app as if from the camera.

**Defenses:**
- D2 hardware attestation: Google Play Integrity (MEETS_STRONG_INTEGRITY) + iOS App Attest on
  every proof session; block rooted, emulated, hooked environments.
- D4 challenges requiring live camera interaction (motion parallax in short video segments).
- D5 sensor cross-checks: gyro/accelerometer coherence with video motion.

**Residual risk:** novel attestation bypasses (attestation is an arms race, not a wall).
**Metric:** % of proof sessions failing attestation; time-to-block on new bypass reports.

### T3 — GPS spoofing / mock location (severity: HIGH)
Fake location apps, mock-location dev settings, or GPS-signal-level spoofing.

**Defenses:**
- D2 attestation blocks mock-location flags and rooted devices (removes the cheap path).
- D5 cross-checks: GPS vs cell-tower vs Wi-Fi BSSID (where OS permits); impossible-travel
  checks across a worker's session history.
- D4 challenges: environment must match a known subject (validator compares against reference).

**Residual risk:** hardware-level spoofing (expensive, out of casual reach).
**Metric:** red-team catch-rate on spoofed-GPS submissions.

### T4 — Replay / duplicate submissions (severity: HIGH)
Same media (or trivially perturbed media) submitted for multiple tasks or by multiple accounts.

**Defenses:**
- D5 perceptual-hash dedup across ALL historical submissions (not just same task).
- D3 per-task challenge nonce inside the signed payload — media is bound to one task instance.
- D1 capture timestamps inside attested session; stale captures rejected.

**Metric:** dedup hit rate; false-positive rate on legitimate re-captures.

### T5 — Worker–validator collusion (severity: MEDIUM-HIGH)
Validators approve fake proofs from friends/ring members.

**Defenses:**
- D6 geo-disjoint assignment: validators assigned OUTSIDE worker's metro AND outside their
  referral graph.
- D6 2-of-3 consensus on high tier; validator accuracy scored against consensus + admin audits.
- Staking gates validator entry; slashing on proven collusion — verdicts appealable to admin
  arbitration (Phase 3+: arbitration panel) so slashing is never circular.

**Metric:** validator pairwise-agreement anomaly detection; slash/appeal outcomes.

### T6 — Sybil farms (severity: MEDIUM)
Mass fake accounts to hoard task claims, farm referrals, or seed validator pool.

**Defenses:**
- D2 device fingerprint binding at signup (one device ↔ limited accounts).
- D8 KYC at first withdrawal (money exits only through a verified human); payout velocity limits.
- Referral rewards vest only after referee's verified-proof volume, not signup.

**Metric:** accounts-per-device distribution; withdrawal-KYC failure rate.

### T-D — Adversarial posters (severity: HIGH, safety not fraud)
Covered in `modules/safety/`: task-category whitelist, banned categories (surveillance of
individuals, person-targeting, unknown-package delivery), poster KYB, address-target consent
rules, worker panic/report button. See blueprint §6.

## 4. Defense layers (canonical numbering, used in code comments)

| ID | Layer | Phase |
|---|---|---|
| D1 | In-app capture only; EXIF is attacker-controlled and NEVER treated as evidence | 1 — done |
| D2 | Hardware attestation (Play Integrity / App Attest) + device fingerprint at signup | 1 — server-side verifiers real; mobile SDK wiring pending (docs/attestation-providers.md) |
| D3 | Signed capture payloads: hash(media+GPS+time+challenge) signed on-device (C2PA-style) | 1 — done |
| D4 | Randomized per-task capture challenges | 1 — done (nonce); gesture/motion challenges are a later enhancement |
| D5 | AI pre-checks: p-hash dedup, genAI detection, vision-LLM match, sensor cross-checks | 1 — done (impossible-travel substitutes for cell/Wi-Fi cross-check; see docs/proof-spec.md §7) |
| D6 | Geo-disjoint staked human validation, 2-of-3 on high tier, appealable slashing | 1 (basic) / 3 (staked) |
| D7 | Liveness — worker-identity assurance ONLY (sampled + high-value); NOT photo authenticity | 1 (sampled) |
| D8 | KYC at first withdrawal + payout velocity limits | 1 — done (docs/payout-rails.md §4) |
| D9 | Red-team program: scripted self-attacks, published catch-rate data | 1, continuous — done (pitch/catch-rate.md) |

## 5. Red-team program (D9)

Scripted attack suite run against our own pipeline every release:
1. Gallery/screenshot submission attempts (must be impossible, not just caught)
2. genAI image for an actual task brief (3 model families)
3. Emulator + virtual camera capture
4. Mock-location + rooted-device capture
5. Replay of previously-accepted media (raw + perturbed)
6. Cross-account duplicate submission

**KPI:** catch-rate per attack class. Gate for Phase 1 exit: >95% on scripted attacks.
Catch-rate data leads the pitch deck — this is a product feature, not just QA.

## 6. Explicit non-evidence

- EXIF metadata (attacker-controlled)
- Self-reported location outside attested session
- Liveness pass (proves worker identity, NOT media authenticity)
- Validator approval alone (validators can be wrong or colluding — hence layers)
