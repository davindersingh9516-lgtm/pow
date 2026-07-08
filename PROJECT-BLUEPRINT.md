# PROOF-OF-REAL-WORLD (PoRW) — Master Project Blueprint v2

> **Read this first.** Single source of truth for the entire project. Any agent or developer joining
> must read this before writing code. v2 incorporates (a) adversarial VC/architect review of v1,
> (b) verified funding-landscape research (July 2026). v1's bootstrap-first plan is replaced by a
> **one-shot pre-seed funding strategy**. Sections marked ⚠️ are open items the founder must close.

**Working title:** Proof-of-Real-World Protocol (codename `porw`)
**Product name / ticker:** TBD Phase 4 (trademark + ticker-collision check first)
**Founder:** solo, India-based, zero starting capital, Python backend, premium-UI/UX mandate.
**Goal:** ONE upfront funding event ($500K–$1.5M pre-seed) at month 4–6, then funded execution to TGE.
**Version:** v2 — 2026-07-08

---

## 1. What we are building (positioning — corrected in v2)

**A verified-work marketplace for the agent economy, whose verification engine becomes a sellable
layer in Act 2.** One line for investors: **"Premise Data for the agent economy."**

AI agents and enterprises post physical-world tasks via API/MCP ("photograph this store shelf",
"verify this address/asset", "test this app from this region"). Funds escrow up front. A nearby
worker completes the task in our mobile app and submits **attested proof** (hardware-attested
in-app capture: camera + GPS + time, cryptographically signed on device). AI checks + staked human
validators verify it. Payment releases on approval.

- **Act 1 (revenue now):** enterprise field-verification campaigns — a market where Premise Data
  raised $150M+ and Streetbees $72M on real revenue. We sell **verified data**, not labor.
- **Act 1.5 (growth kicker + narrative):** the agent/MCP API — AI agents hiring verified humans.
  This is what makes us venture-scale and CEX-narrative-relevant.
- **Act 2 (expansion):** verification-as-a-service — other marketplaces (RentAHuman-likes) submit
  proofs to our validator network and pay per verification.

v1 claimed "we are a layer, not a marketplace" while speccing a full marketplace. Corrected:
**we ARE a marketplace first**; the layer is where it compounds. Identity confusion kills pitches.

**The moat is anti-fraud.** Not the app, not the map. The attested-capture + genAI-detection +
staked-validation pipeline, red-teamed against ourselves, with published catch-rate data. The demo
moment is a spoofed proof getting caught live.

---

## 2. Verified market research (July 2026) — unchanged from v1, still valid

| Fact | Number | Meaning |
|---|---|---|
| Surge AI revenue 2024 (human eval/RLHF, bootstrapped) | ~$1.2B | Companies pay big cash for human-in-the-loop work |
| Scale AI 2024 / Meta stake | ~$870M rev / $14.8B for 49% | Labs want independent alternatives |
| Data-labeling market | $2.3B (2026) → $6.5–18B, ~23% CAGR | Growing cash market |
| Sapien (tokenized DIGITAL labeling) | 1.9M users, Binance listing Nov 2025 | Digital seat taken; proves category is Binance-listable; sets the listing bar |
| PublicAI ("Human Layer of AI", digital) | $10M raised, ~$14M client revenue | Second confirmation digital seat is taken |
| RentAHuman.ai (agents hire humans, physical) | ~500–650K signups in weeks; YC S26 | Supply cold-start is easy; demand pull from agents is REAL enough for VCs |
| RentAHuman gaps | no token (founder refuses); <100 active agent employers; NO verification layer; 6 documented fraud classes (arXiv) | **Our wedge: verification-first, enterprise-revenue-backed** |
| x402 (Coinbase agent-payment rail) | 154–165M+ txns by 2026; volume reports conflict ($50M cumulative vs ~$600M annualized — avg txn is tiny); in Binance Wallet; CV invested in Kite (x402 L1) | Build ON it (fallback: plain USDC + own escrow); cite txn count, not volume, in the deck |
| FrodoBots/BitRobot ("verifiable robotic/physical work") | $6M seed Feb 2025 (Solana Ventures) | VCs already fund proof-of-physical-work |
| Mercor (humans-for-AI marketplace, non-crypto) | $350M @ $10B, Oct 2025 | Ceiling of the category |

**Competitive matrix (v2 — the full board, not just crypto):**

| Competitor | What they have | Why we win / our answer |
|---|---|---|
| Premise, Streetbees, Roamler, BeMyEye, Field Agent, Gigwalk | Decade of enterprise contracts, supply density, 40–60% spreads | No agent API, no attested-proof pipeline, no crypto rails. Our answer to "why can't Premise add an agent API in a quarter": their margin lives on opaque spreads and closed data; agent-native escrow + open verification is a rebuild, not a feature. Still — speed matters. |
| RentAHuman (YC, ~$12M raised) | Viral supply, agent narrative, MCP | No verification layer (their documented weakness IS our product); founder publicly anti-token; we sell to enterprises they can't serve. Sharpest threat = they build verification; our answer: verification-first DNA + enterprise revenue + 12-month head start on validator network. |
| Sapien / PublicAI | Tokenized staked validation, scale, listings | Digital-only. Physical proof is a different threat model (GPS, attestation, genAI photos) — our specialization. Risk: they go physical; answer: same as above — speed + enterprise contracts. |

---

## 3. Unit economics (v2 — new; per-task P&L is a required deck slide)

Reference task: retail shelf audit / address verification, priced to enterprise at **$3.00**.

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

Rules derived from this:
- **Take rate 40–50% gross** (we sell verified data, not labor arbitrage — incumbents run 40–60%).
  v1's 15–25% was underwater; the 8–10% agent-API fee is repositioned as a loss-leader for narrative.
- **Tiered verification:** most tasks do NOT need 2-of-3 consensus. AI-only for low-stakes,
  consensus reserved for high-value/regulated tasks. Liveness on sampling + high-value only.
- **Validator economics (v1 gap, now defined):** validators earn a per-review fee (~$0.15–0.25),
  target 20–30 reviews/hr ⇒ $3–7/hr+ (strong in target metros), funded from the take rate. Staking
  gates entry and collateralizes honesty; slashing needs an *appealable* final verdict (see §5).
- Worker economics KPI: a worker must be able to earn a meaningful monthly amount in a dense metro
  — thin task supply per worker = churn. Track **tasks/active-worker/week** and **worker $/month**.

---

## 4. Product components

1. **Worker Mobile App** (Expo/RN, TypeScript) — geo task feed, guided attested proof capture,
   wallet, streaks/reputation, referrals. Premium UI/UX rules in §7.
2. **Task API + MCP server** — `POST /v1/tasks`, escrow, webhooks; MCP so Claude/GPT agents hire
   humans natively. **Ships in Phase 1 (moved up from v1 Phase 2) — it is the headline demo.**
3. **Verification pipeline** — the moat; full spec in §5.
4. **Enterprise Dashboard** (Next.js) — campaigns, live proof map (the sales demo), exports,
   billing. **Fiat-clean surface: no token/crypto language anywhere enterprise buyers look.**
5. **Admin Panel** (Next.js) — review queue, fraud dashboards (catch-rate metrics from day 1),
   disputes console, user/task moderation, payouts, feature flags.
6. **Public Explorer** — Phase 4+, transparency asset for exchanges.

## 5. Verification & anti-fraud architecture (v2 — rewritten; this is the company)

**`docs/threat-model.md` is written BEFORE proof-spec v2 and before feature code.** Threats ranked:
genAI-generated imagery, camera injection (virtual cameras on rooted devices), GPS spoofing/mock
location, replay/duplicate submissions, worker-validator collusion, sybil farms.

Layered defense (all MVP-scope unless marked):
1. **In-app capture ONLY** — no gallery uploads. EXIF is attacker-controlled and is NOT treated as
   evidence.
2. **Hardware attestation:** Google Play Integrity + iOS App Attest on every proof session; block
   rooted/emulated/mock-location devices; device fingerprint binding at signup (sybil layer 1).
3. **Signed capture payloads:** hash(media + GPS + timestamp + challenge) signed on-device inside
   the attested session — a C2PA-style provenance chain per proof.
4. **Randomized capture challenges:** per-task nonce gestures/overlays (e.g., "include today's
   code card / pan left slowly") — defeats pre-generated and genAI imagery cheaply.
5. **AI pre-checks:** perceptual-hash dedup, genAI-image detection pass, vision-LLM task-match
   scoring, sensor cross-checks (GPS vs cell/Wi-Fi where available).
6. **Human validation, geo-disjoint:** validators are assigned OUTSIDE the worker's metro/referral
   graph (collusion resistance). 2-of-3 consensus on high tier; slashing verdicts appealable to
   admin arbitration (Phase 3+: arbitration panel) — fixes v1's circular "final verdict" problem.
7. **Liveness** used for worker-identity assurance (sampled + high-value tasks), explicitly NOT
   treated as proof-of-photo-authenticity — separate threat models.
8. **KYC at first withdrawal** (not signup), device attestation at signup, payout velocity limits.
9. **Red-team program (Phase 1):** we attack our own pipeline (spoofed GPS, genAI photos, replay,
   emulators) and publish internal catch-rate data. **This data leads the pitch deck.**

## 6. Missing wiring from v1 — now specified (MVP-critical set)

- **Disputes/arbitration:** `disputes/` module. Poster dispute window (72h), re-review flow,
  refund path, dispute fee to deter abuse, SLA. State machine already has `DISPUTED` — now wired.
- **Task safety + poster KYB:** task-category whitelist (retail audit, address/asset verify,
  app-testing, mapping); banned categories (surveillance of individuals, anything targeting a
  person, deliveries of unknown packages); poster KYB for enterprise, agent-poster registration +
  deposit for API posters; address-target consent rules. Worker safety policy + panic/report
  button. (This is also the liability firewall — ToS + category limits now; micro-insurance later.)
- **Proof-data privacy (day 1, not Phase 3):** consent flow at capture; media encrypted at rest;
  retention policy (90-day full-res → thumbnail+hash); worker location-history minimization;
  biometric/liveness data handled under GDPR Art.9/DPDP rules with named processor; deletion API.
- **Notifications:** Expo push from Phase 1 (time-to-fill KPI depends on it).
- **Payout rails matrix (v1 hand-waved):** India-cluster workers → **INR/UPI payouts** (30% VDA tax
  + 1% TDS + bad off-ramps make USDC wrong for Indian workers); global/agent-paid flows → USDC on
  Base via named custody/payout partner (never self-custody user funds; "custodial-light" is not a
  licensing category). Decision matrix per corridor lives in `docs/payout-rails.md`. ⚠️ pick
  partners during Phase 2 legal work.
- **Poster billing rails:** Stripe/Razorpay invoicing for enterprises (entity question → §9).
- **Task lifecycle completeness:** claim contention (single-claim lock + timeout), expiry/relist,
  no-show penalties, poster cancellation/refund rules, partial-proof resubmission (one retry).
- **Marketplace liquidity plan:** ONE dense metro first. Supply recruited ONLY against sold demand
  (per-campaign, per-neighborhood). Signups ≠ retention — RentAHuman's 500K signups / <100
  employers is the cautionary tale, not the target.

## 7. Premium UI/UX — hard requirements (unchanged from v1, still binding)

1. Design tokens first (`apps/mobile/theme/` + Tailwind preset); no raw hex/font values in feature
   code; dark default + light supported.
2. Identity: near-black surfaces, electric-green "verified" accent, display font for numerals +
   clean text font. Bar: Linear / Phantom / Arc.
3. Motion: reanimated, 150–250ms ease-out; celebratory moments on proof-accepted + payment-released;
   skeletons everywhere, never blank screens.
4. **Proof capture flow = the product.** Full-screen guided camera, overlays for challenges,
   haptics, progress, offline queue. 30–40% of mobile design effort.
5. Trust surfaces: escrow status + full verification trail visible on every task/proof.
6. 44px+ targets, haptics, designed empty/error states, 60fps lists (FlashList).
7. Web: same tokens; the live proof-map is the enterprise sales demo — make it beautiful.

## 8. Tech stack (unchanged) + repo structure (v1 §5 layout stands, plus)

Python 3.12/FastAPI · PostgreSQL16+PostGIS · Redis+Celery · Expo RN (TS) · Next.js 15 dashboards ·
Base/x402 later · free tiers till raise, then real infra (~$200–500/mo).

Repo additions in v2: `modules/disputes/`, `modules/safety/` (moderation, KYB, banned categories),
`modules/attestation/` (Play Integrity/App Attest, signed payloads), `docs/threat-model.md`,
`docs/payout-rails.md`, `docs/unit-economics.md`, `pitch/` (deck, per-task P&L, catch-rate data,
LOIs, use-of-funds).

## 9. Legal & entity (v2 — moved PRE-raise; was Phase 3, that was backwards)

- **FEMA is the real India blocker:** Indian-resident founder holding a foreign topco = ODI under
  LRS ($250K/yr cap); crypto-trading activity expressly barred under OI rules; round-tripping
  prohibited; Form FC filings mandatory. **Engage a FEMA-literate lawyer BEFORE signing any SAFE
  into an offshore entity.** Common solve: Singapore/Delaware devco now, Cayman Foundation + BVI
  token stack only at Phase 4; some founders relocate (Dubai) pre-raise. ⚠️ founder decision.
- Standard raise instrument: **post-money SAFE + token warrant side letter** — means we commit to
  token optionality contractually at pre-seed ⇒ draft tokenomics table + token counsel review must
  exist BEFORE the term sheet, not Phase 4.
- **Scrub all public/worker-facing points→token promises** (v1 had them; deleted). Points are an
  internal loyalty ledger; token conversion is undisclosed optionality until counsel signs off.
  No "buyback-and-burn" language in any public doc pre-TGE.
- Privacy/biometric policy live before the first proof is stored (§6). Entity setup runs 4–8 weeks
  — start parallel with Phase 1 build.

## 10. Phases (v2 — resequenced for a one-shot raise)

### Phase 0 — Foundation (weeks 1–2) · ₹0
Repo scaffold; FastAPI+PostGIS+Alembic; Expo shell + design tokens; CI.
**Write `docs/threat-model.md` + privacy baseline + `docs/unit-economics.md` first.**
**Gate:** end-to-end dev environment + threat model reviewed.

### Phase 1 — Fundable MVP + pipeline of proof (weeks 3–12) · ₹0–15K
Build: attested proof loop (§5 items 1–5, 8), points ledger (double-entry), admin review queue +
fraud dashboard, disputes v1, safety whitelist + poster KYB-lite, push notifications, wallet.
**MCP server + Task API v1 ship here** — the "AI agent hires a verified human, watch the proof
arrive" demo. **Red-team ourselves; log catch-rate data.**
**In parallel from week 1 (not after):** enterprise pilot outreach — 20+ targets in retail
execution/address-KYC/asset-verification/mapping; goal 2 paying pilots + 3 LOIs by week 12. Seed
supply only in ONE metro, only against pilot demand.
**Gate:** 100+ verified real tasks, red-team catch-rate >95% on scripted attacks, ≥1 paying pilot
+ ≥2 LOIs, MCP demo video. These are the deck's proof points.

### Phase 2 — THE RAISE (months 3–6, overlaps Phase 1 tail) · funded by pilot revenue
**Target: $500K–$1.5M pre-seed, SAFE + token warrant, $8–12M cap (crypto median: ~$10M for
$250K–$1M; dilution 15–18%).**
⚠️ **IMMEDIATE DEADLINES (as of 2026-07-08):** Alliance ALL18 regular deadline **July 22, 2026**
(program starts Sep 7); YC Fall 2026 deadline **July 27, 2026** (decision by Aug 28, batch Oct–Dec).
Both explicitly accept pre-product/solo founders. **Apply to Alliance NOW with concept + research +
whatever demo exists** — interview invite ~1 week, decision 1–2 days after interview, costs nothing;
if rejected, reapply next cohort with Phase-1 traction. Alliance is also rolling between cohorts.

Application ladder (parallel, not sequential; verified July 2026):
| Program | Check | Terms | India-fit | Status/cadence |
|---|---|---|---|---|
| **Alliance DAO** (anchor) | $500K + auto $500K follow-on at seed | SAFE at $5M post (~10%) + 1:1 token side letter; pre-product OK, solo encouraged (~39% of applicants) | best: 2wk NYC in-person + ~7wk remote; visa assistance | **ALL18 deadline Jul 22, 2026**; ~2-3 cohorts/yr + rolling review; ~3-5wks app→money |
| **YZi Labs EASY Residency / MVB track** | up to $500K ($150K/5% SAFE + $350K uncapped SAFE) | agentic economy = named focus area; $1B BNB Builder Fund; CertiK $1M audit grant pool | Indian founders admitted (S2); 5wk online + 5wk in-person (S4 Bhutan — easy from India); costs covered | rolling, year-round |
| **Y Combinator** | $500K ($125K/7% + $375K uncapped MFN); USDC payout option since 2026 | RentAHuman (solo, agent-economy) = in-house precedent; ~1 in 5 of S26 batch solo | 3mo SF + visa lead-time (YC assists) | **Fall 2026 deadline Jul 27, 2026** |
| **Colosseum (Solana)** | $250K to EVERY accelerator admit | SAFE + token warrant; solo OK; Eternal Sprint = apply anytime | remote entry (hackathon/sprint); 2wk SF in accelerator | 2 hackathons/yr + rolling Eternal Sprint. Only if willing to build on Solana |
| a16z **speedrun** (CSX appears dormant since Jun 2025 — do not plan around it) | $500K/10% SAFE + $500K reserved follow-on + ~$5M credits | sector-agnostic incl. crypto×AI; solo explicitly OK; Global Founders Program handles visas (India included) | 12wk SF | SR007 closed; watch SR008 |
| **Outlier Ventures Base Camp** | ~$200K (varies per cohort; equity + token) | DePIN/DeAI/AI×Crypto tracks — direct thesis fit | **fully remote, global** — zero visa friction | 2026 cohort applications open |
| Antler India (fallback, no US visa needed) | ₹4Cr (~$470K) / ~11% | AI-first framing required; Bengaluru residency; co-founder-matching pressure | native | next edition TBA |
| Founders Inc (f.inc) | $100–250K / 4–7% | earliest-stage, demo-driven, crypto×AI friendly | SF lab visit required, own visa | rolling; response ~1 month |
| Crypto pre-seed funds/angels around the anchor (incl. Coinbase Ventures via warm intro — strong x402/agent thesis) | $25–250K each | SAFE+warrant | remote | 6–10wks from first meeting |
Dead/avoid: Consensys Fellowship (defunct), NEAR Horizon (status unclear), Base Batches 2026 (deadline
passed Mar 9; watch 2027 cycle — $10K grant + $50K BEF investment for top teams, supplement only).
Pitch construction (anti-red-flag, from verified investor checklists): lead with **the payer**
(enterprise pilots + agent demand), never the earner (X-to-earn pattern = auto-pass); founder
story slide (⚠️ founder writes: why me, why this market, shipping record — KYC'd, public GitHub);
per-task P&L; catch-rate data; competitive-response matrix (§2); **use of funds:** founding
engineer + ops/QA lead for review queue + part-time BD, 18-month milestones (1 dense metro
saturated, $20–30K MRR, validator v1 live, fraud <1%, 100K quality workers).
Entity/FEMA work runs parallel (§9). Grants/hackathons (Base, BNB Hack series, ETHGlobal)
continue as supplements, not the plan.
**Gate:** money wired. **Kill/pivot criteria (funded-path):** if by month 7 no term sheet AND
pilots don't renew AND tasks/worker/week <2 in the focus metro → stop, reassess honestly.

### Phase 3 — Funded build-out (months 6–12)
Hire founding engineer + ops lead. One metro to saturation, then metro #2. Open validator program
(geo-disjoint assignment, per-review fees, appealable slashing). Payout rails per §6 matrix.
x402/USDC agent escrow live (fallback: plain USDC + own escrow contract). Enterprise dashboard
GA; VaaS pilot with 1 external marketplace. Real infra + SOC2-track practices.
**Gate:** $20–30K MRR, fraud slip-through <1%, W4 worker retention >15%, tasks/worker/week ≥3.

### Phase 4 — Token design + TGE prep (months 12–16) · raise/revenue-funded
Tokenomics finalized with counsel (draft existed pre-raise via warrant); Cayman/BVI issuer stack;
fixed supply on Base; validator staking + slashing collateral; worker staking for task tiers;
emissions ONLY against verified work; ≥55% community, ≤15% team (24mo vest, 6mo cliff), no public
presale. Contracts in Foundry + **audit before mainnet** (CertiK grant pool if YZi path). Public
Explorer ships. Community = earners: proof-volume stats, verified-worker badges, Discord ops.
**Gate:** audit passed, legal sign-off, sustained revenue, snapshot rules published 60 days ahead.

### Phase 5 — TGE + liquidity (months 16–20)
TGE on Base; DEX liquidity (Aerodrome/Uniswap); Binance Alpha / MEXC / Gate / Bitget first.
**Gate:** healthy 90-day post-TGE — usage growing, holders ≈ users, no emission death-spiral.

### Phase 6 — Binance-tier push (months 20–26)
Bar (Sapien benchmark): ~1M genuine workers, high daily verified-proof volume, named enterprise
logos, live revenue/burn stats. Listing-campaign budget $300–800K in tokens from treasury only.
Narrative: "the verification layer of the agent economy" + x402/Base alignment.

## 11. Funding benchmarks (what traction bought what — calibrate expectations)

| Company | Raise | Traction at raise |
|---|---|---|
| PublicAI | $2M seed (2024) | pre-product; pure team pedigree (route closed to us) |
| Grass | $3.5M seed | 100K downloads, $0 revenue |
| FrodoBots/BitRobot | $6M seed (2025) | proof-of-physical-work thesis — our category, funded |
| Sapien | $10.5M (Variant) | 100K workers + 17 enterprise partners |
| RentAHuman | YC + ~$12M (2026) | 500K signups + $20K MRR in 2 weeks (hype-cycle pull) |
| PublicAI Series A | $8M | ~1M contributors + $14M cumulative revenue |

Our Phase-1 package (paying pilots + LOIs + attested-proof demo + catch-rate data + MCP demo)
targets the $500K–$1.5M band — above "pedigree-only", below "100K-workers" requirements.

## 12. Risks (v2)

1. **Agent demand still embryonic** → enterprise revenue is the engine; agent API is the kicker.
2. **Fraud** → §5 stack + red-team + catch-rate KPI from day 1. If catch-rate claims can't be
   demonstrated live, the pitch dies — invest here first.
3. **RentAHuman builds verification / Premise adds agent API** → speed + verification-first DNA +
   enterprise contracts; revisit quarterly.
4. **Solo-founder discount (~2× conversion penalty, verified)** → named advisor bench (tokenomics,
   field-ops, security) with small equity; "founding team funded by this round" framing; consider
   fractional/late cofounder. ⚠️ founder action.
5. **FEMA/entity missteps** → lawyer before term sheet; no personal offshore token holdings.
6. **X-to-earn pattern-matching** → payer-led pitch; no public token promises; enterprise surface
   fiat-clean.
7. **Regulatory (worker payments, biometrics, VDA tax)** → §6 privacy day-1, KYC-at-withdrawal,
   INR rails for Indian workers, geo-gating at TGE.

## 13. KPIs (single dashboard from Phase 1)

Verified proofs/day · red-team catch-rate · fraud slip-through % · tasks/active-worker/week ·
worker $/month · W1/W4 retention · time-to-fill · pilot MRR + renewal · dispute rate + resolution
SLA · validator consensus accuracy + earnings/hr · (post-TGE) % staked, burn vs emission.

---

*v2 synthesized from: adversarial VC/architect review (July 2026) + verified funding research
(Alliance, YZi Labs EASY/MVB, a16z CSX, YC terms; Carta SAFE/valuation norms; FEMA/ODI rules;
Sapien/PublicAI/Grass/RentAHuman/FrodoBots raise benchmarks). Re-verify competitive table before
Phase 4. v1 archived in git history.*
