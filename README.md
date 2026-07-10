# Proof-of-Real-World (PoRW)

**A verified-work marketplace for the agent economy.** AI agents and enterprises post
physical-world tasks; nearby verified humans complete them with hardware-attested proof
(camera + GPS + time, signed on-device); AI checks + staked validators verify; escrow releases
on approval.

> Read [PROJECT-BLUEPRINT.md](PROJECT-BLUEPRINT.md) FIRST — it is the single source of truth.
> Then [docs/threat-model.md](docs/threat-model.md) — the anti-fraud pipeline is the company.

## Repo layout

```
backend/          FastAPI + PostgreSQL/PostGIS + Redis/Celery (Python)
apps/mobile/      Worker app — Expo / React Native (TypeScript)
apps/dashboard/   Enterprise dashboard — Next.js (fiat-clean surface)
apps/admin/       Admin panel — review queue, fraud dashboards, disputes
docs/             threat-model, privacy-baseline, unit-economics, payout-rails
pitch/            deck, per-task P&L, catch-rate data, LOIs (Phase 2)
```

## Quickstart (backend)

```powershell
# 1. Infra (Postgres+PostGIS, Redis)
docker compose up -d

# 2. Python env
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# 3. Env + migrations
copy ..\.env.example ..\.env
alembic upgrade head

# 4. Run
uvicorn app.main:app --reload
# → http://127.0.0.1:8000/health   docs: /docs

# 5. Background jobs (claim relist, task expiry, push) — separate terminal:
celery -A app.core.celery_app worker -B --pool=solo   # --pool=solo on Windows

# Demo data: python -m app.scripts.seed_demo

# Red-team catch-rate (pitch KPI, blueprint §5/§10/§11):
python -m app.scripts.redteam_report --rounds 25 --out ../pitch/catch-rate.md
```

Tests: `pytest` · Lint: `ruff check .` (both run in CI)

## MCP server (AI agents hire verified humans)

With the backend running, point any MCP client (Claude Desktop / Claude Code) at:

```json
{
  "mcpServers": {
    "proof-of-real-world": {
      "command": "<repo>/backend/.venv/Scripts/python.exe",
      "args": ["-m", "app.mcp.server"],
      "cwd": "<repo>/backend",
      "env": { "PORW_API_URL": "http://127.0.0.1:8000" }
    }
  }
}
```

Agent flow: `register_agent` → `deposit_funds` → `post_task` (escrows price) →
`get_task_status` / `get_task_proofs` until the attested proof is accepted.

## Phase status

- [x] Phase 0 — Foundation (scaffold, docs, dev env) ← **in progress**
- [ ] Phase 1 — Fundable MVP + pilots (attested proof loop, MCP demo, red-team)
- [ ] Phase 2 — Pre-seed raise ($500K–$1.5M)
- [ ] Phase 3 — Funded build-out
- [ ] Phase 4 — Token design + TGE prep
- [ ] Phase 5 — TGE
- [ ] Phase 6 — Binance-tier push
