# PoRW Ops Dashboard (Next.js 16)

Live operations surface: KPI overview, **live proof map** (the sales demo), and the
review queue with approve/reject/retake actions wired to escrow.

Runs as an auto-provisioned admin identity (dev X-User-Id auth). The enterprise
poster-facing view (campaigns, exports, billing — strictly fiat-clean per blueprint
§4) builds on this same app later; keep internal ops language out of shared
components.

## Run

```powershell
# backend up first: uvicorn app.main:app  (+ python -m app.scripts.seed_demo)
npm run dev          # → http://localhost:3000
```

Set `NEXT_PUBLIC_PORW_API` if the backend isn't on `http://127.0.0.1:8000`.

## Pages

- `/` — KPI tiles (open tasks, awaiting review, accepted, flagged, paid, escrow held)
  + recent proofs table; polls every 5s
- `/map` — dark live map (CARTO tiles), proof markers colored by status with a
  fixed legend (status is never color-alone); polls every 4s
- `/review` — oldest-first queue: verification checks per proof, approve & pay /
  request retake / reject
