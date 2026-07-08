# PoRW Privacy Baseline v1

> Day-1 requirement (blueprint §6): this policy is live BEFORE the first proof is stored.
> Applies to worker media, location, identity, and biometric/liveness data.

**Status:** Draft v1 — 2026-07-08. ⚠️ Needs DPDP/GDPR counsel review before public launch
(runs parallel with Phase 2 entity work).

## 1. Data inventory

| Data | Source | Sensitivity | Basis |
|---|---|---|---|
| Proof media (photo/video) | In-app capture | High (may contain bystanders/property) | Contract (task performance) + consent at capture |
| Capture GPS + timestamp | Attested session | High (worker location) | Contract; minimized (see §3) |
| Device fingerprint + attestation verdicts | Signup / proof session | Medium | Legitimate interest (fraud prevention) |
| KYC identity docs | First withdrawal | High | Legal obligation |
| Liveness/biometric data | Sampled + high-value tasks | **Special category** (GDPR Art. 9 / DPDP) | Explicit consent; named processor only |
| Poster/task data | API / dashboard | Medium | Contract |

## 2. Consent flow at capture

Before every proof session the worker sees: what is captured (camera, GPS, time, device
signals), who sees it (AI checks, assigned validators, the poster), retention period, and
deletion rights. One-tap accept; refusal aborts the task claim without penalty beyond relist.

## 3. Minimization & retention

- Media encrypted at rest (server-side, per-object keys). TLS in transit everywhere.
- **Retention: 90 days full-resolution → thumbnail + perceptual hash + verification verdict
  thereafter.** Full-res purge is automated, logged, and audited.
- Worker location history: only capture-session coordinates are stored; NO continuous/background
  location tracking, ever. Coarse geohash used for task-feed matching.
- Bystander faces / license plates in proof media: blurred before poster delivery (Phase 1:
  automated pass; disputes see originals under admin control).
- Biometric/liveness: processed by a named third-party processor under DPA; ⚠️ processor
  selection = Phase 1 task; raw biometrics never stored on our infra; verdict-only retained.

## 4. Rights & deletion

- Deletion API: worker-initiated account + data deletion; media already delivered to posters
  under contract survives per ToS, everything else purged within 30 days.
- Export: workers can export their proof history + earnings ledger.
- KYC data: stored by KYC vendor, not us; we hold verdict + reference ID only.

## 5. India-specific (DPDP Act)

- Consent notices in English + Hindi at minimum for the first metro.
- Data-fiduciary obligations tracked; significant-data-fiduciary thresholds monitored.
- VDA/tax records (payouts) retained per statutory requirement, separate from proof media.

## 6. Enterprise surface

Dashboard/API delivers verified data products, PII-minimized: posters get proof media +
verdict + coarse location, never worker identity, device data, or contact info.
