# PoRW Unit Economics v1

> Per-task P&L is a required pitch-deck slide (blueprint §3). This doc is the working model;
> update it with REAL cost data as soon as Phase 1 produces any. Every pricing decision must
> reconcile against this file.

**Status:** v1 — 2026-07-08, mirrors blueprint §3. Numbers are pre-pilot estimates.

## 1. Reference task P&L

Reference task: retail shelf audit / address verification, enterprise price $3.00 (single-validator tier).

| Line | AI-only tier | Single-validator tier | Consensus tier (2-of-3) |
|---|---|---|---|
| Price to enterprise | $1.50 | $3.00 | $5.00+ |
| Worker payout | $0.90 (60%) | $1.65 (55%) | $2.50 (50%) |
| Validator fee(s) | — | $0.20 | $0.55 |
| Attestation + AI checks (vision, genAI-detect, hashing) | $0.04 | $0.06 | $0.08 |
| Liveness (sampled, not universal) | $0.01 avg | $0.03 avg | $0.10 |
| Storage/egress + payout rails | $0.05 | $0.08 | $0.12 |
| Fraud/refund reserve (target <1.5% slip) | $0.03 | $0.05 | $0.08 |
| **Platform net** | **$0.47 (31%)** | **$0.93 (31%)** | **$1.57 (31%)** |

## 2. Pricing rules (binding)

1. **Take rate 40–50% gross.** We sell verified data, not labor arbitrage; incumbents
   (Premise/Streetbees class) run 40–60% spreads. Anything under 40% needs founder sign-off.
2. **Agent-API fee 8–10% is a LOSS-LEADER** for the narrative, not the business model. Never
   extrapolate company economics from it.
3. **Tiered verification.** Default tier chosen by task value + poster risk profile:
   - AI-only: low-stakes, high-volume (app testing, simple photo confirmation)
   - Single validator: standard enterprise field tasks
   - 2-of-3 consensus: high-value / regulated / dispute-prone categories
4. **Liveness on sampling + high-value only** — universal liveness destroys the margin (and is
   the wrong threat model, see threat-model.md D7).

## 3. Validator economics

- Per-review fee $0.15–0.25, funded from the take rate.
- Target throughput 20–30 reviews/hr ⇒ **$3–7+/hr** (strong in target metros).
- Staking gates entry and collateralizes honesty; slashing requires an appealable verdict.

## 4. Worker economics

A worker in a dense metro must be able to earn a meaningful monthly amount or they churn.

| KPI | Definition | Phase-1 target |
|---|---|---|
| tasks/active-worker/week | claimed+completed / weekly active workers | ≥3 (kill-signal if <2 at month 7) |
| worker $/month | median verified earnings, active workers | track from day 1; grow via density not breadth |
| W1/W4 retention | workers active 1wk/4wk after first task | W4 >15% (Phase 3 gate) |

Rule: **supply is recruited ONLY against sold demand** (per-campaign, per-neighborhood).
Signups are a vanity metric (RentAHuman: 500K signups, <100 employers).

## 5. Cost lines to validate in Phase 1 (currently estimates)

- [ ] Vision-LLM + genAI-detect cost per proof at real image sizes
- [ ] Play Integrity / App Attest quota costs at volume
- [ ] Storage/egress with 90-day full-res retention policy
- [ ] INR/UPI payout cost per transaction (vs the $0.05–0.12 line)
- [ ] Actual fraud slip-through rate → refund reserve calibration
