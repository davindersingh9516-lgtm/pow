# PoRW Payout & Billing Rails v1

> Decision matrix per corridor (blueprint §6). ⚠️ Partner selection happens during Phase 2
> legal work — nothing here is signed. Rule zero: **never self-custody user funds** —
> "custodial-light" is not a licensing category.

**Status:** Draft v1 — 2026-07-08.

## 1. Worker payout corridors

| Corridor | Rail | Why | Open items ⚠️ |
|---|---|---|---|
| India workers (first metro) | **INR via UPI** through payout partner | 30% VDA tax + 1% TDS + bad off-ramps make USDC wrong for Indian workers; UPI is instant + free for the worker | Partner shortlist (RazorpayX / Cashfree Payouts / Decentro class); TDS handling on gig payouts; GST treatment |
| Global workers (Phase 3+) | **USDC on Base** via named custody/payout partner | Agent-economy alignment, x402 compatibility, low fees | Custody partner selection; travel-rule compliance; per-country geo-gating |
| Agent-paid flows | x402 (fallback: plain USDC + own escrow) | Native agent payments; 154M+ txns on rail | x402 volume numbers conflict — cite txn count, never volume, in deck |

Payout controls (all corridors): KYC at first withdrawal, payout velocity limits,
min-withdrawal threshold, fraud-hold window aligned with dispute window (72h).

## 2. Poster billing

| Poster type | Rail | Notes |
|---|---|---|
| Enterprise (India) | Razorpay invoicing, INR | GST invoice; NET-15/30 for pilots |
| Enterprise (global) | Stripe invoicing, USD | Entity question decides Stripe country (§9 blueprint — FEMA) |
| AI agents / API posters | USDC escrow up front (x402 when live) | Registration + refundable deposit; no credit |

Escrow rule: **funds escrow before task goes live**, worker payout releases on approval,
refund path on dispute resolution. Internal ledger is double-entry from day 1
(`modules/wallet/`), regardless of rail.

## 3. Points ledger vs money (compliance wall)

- Phase 1 internal "points" = loyalty ledger, backed 1:1 by escrowed fiat/USDC, redeemable via
  the corridors above. NO public statement links points to any future token (blueprint §9).
- Enterprise-facing surfaces stay fiat-clean: no token/crypto language anywhere posters look.

## 4. Withdrawal engine (implemented, dev-rail only — threat-model D8)

`POST /v1/wallet/withdraw` — the internal ledger side of a payout is real and
tested (`backend/tests/test_withdraw.py`); it debits the internal AVAILABLE
account and credits EXTERNAL. It does NOT yet move real money anywhere — no
UPI/USDC rail is wired to the EXTERNAL leg. That integration is the actual
Phase 2 payout-partner work; this engine is what a real rail plugs into.

Controls enforced today:
- **KYC-gated**: `user.kyc_status` must be `VERIFIED` (submit via
  `POST /v1/users/kyc`, admin-reviewed via `/v1/review/kyc`, same pattern as
  poster KYB) — never auto-approved.
- **72h payout hold**: escrow released to a worker in the last
  `payout_hold_hours` (default 72, matches the dispute window) is excluded
  from the withdrawable balance, even though it's part of `available_cents`.
- **Velocity limits**: `withdrawal_max_count_per_24h` (default 3) and
  `withdrawal_max_cents_per_24h` (default 50,000) per user.
- **Minimum withdrawal**: `withdrawal_min_cents` (default 100).

## 5. Decision log

| Date | Decision | Reason |
|---|---|---|
| 2026-07-08 | India-first payouts in INR/UPI, not USDC | Tax + off-ramp reality for Indian workers |
| 2026-07-10 | Withdrawal engine built as an internal-ledger primitive first, real rail deferred | The KYC gate + velocity limits + payout hold are rail-independent controls; wiring a real UPI/USDC partner is a distinct, later integration |
| 2026-07-08 | Build on x402 with plain-USDC fallback | Rail is real (txn count) but young; avoid hard dependency |
