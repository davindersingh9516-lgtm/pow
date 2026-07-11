"""One-command investor-demo driver — walks the full story against a LIVE server
(not TestClient): an agent posts an escrowed task, a worker submits an honest attested
proof and gets paid, then two fraud beats land flagged in the review queue with a
human-readable reason each. Reproducible on demand — no manual steps, no screenshots
of one-off runs (blueprint §10 Phase 1 exit gate).

Usage (backend/, venv active, `uvicorn app.main:app --reload` already running):
    python -m app.scripts.demo_flow [--api http://127.0.0.1:8000] [--lat 19.0760] [--lng 72.8777]

Safe to re-run — creates a fresh agent/poster and workers every run. Open the
dashboard (http://localhost:3000) before or during the run to watch it live.
"""

import argparse
import base64
import hashlib
import json
import uuid
from datetime import UTC, datetime

import httpx
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.modules.attestation.crypto import compute_payload_hash


def _sha() -> str:
    return hashlib.sha256(uuid.uuid4().bytes).hexdigest()


def _keypair() -> tuple[Ed25519PrivateKey, str]:
    priv = Ed25519PrivateKey.generate()
    pub = base64.b64encode(priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()
    return priv, pub


def _new_user(client: httpx.Client, role: str, name: str) -> dict:
    resp = client.post("/v1/users", json={"role": role, "display_name": name})
    resp.raise_for_status()
    return resp.json()


def _upload(client: httpx.Client, worker: dict) -> dict:
    resp = client.post(
        "/v1/media/upload",
        json={"kind": "photo", "data_b64": base64.b64encode(uuid.uuid4().bytes).decode()},
        headers={"X-User-Id": worker["id"]},
    )
    resp.raise_for_status()
    return resp.json()


def _open_session(client: httpx.Client, task_id: str, worker: dict, pub: str) -> dict:
    resp = client.post(
        f"/v1/tasks/{task_id}/capture-session",
        json={"device_fingerprint": _sha(), "device_platform": "android", "device_pubkey": pub},
        headers={"X-User-Id": worker["id"]},
    )
    resp.raise_for_status()
    return resp.json()


def _submit(
    client: httpx.Client,
    task_id: str,
    worker: dict,
    session: dict,
    priv: Ed25519PrivateKey,
    *,
    lat: float,
    lng: float,
    reuse_sha256: str | None = None,
) -> httpx.Response:
    captured_at = datetime.now(UTC).replace(microsecond=0)
    if reuse_sha256 is not None:
        # storage_key is ignored server-side (derived from sha256) — just needs to
        # satisfy the schema's min_length, see proofs/schemas.py MediaIn.
        media = [{"kind": "photo", "storage_key": "reused", "sha256": reuse_sha256,
                  "phash": reuse_sha256[:16]}]
    else:
        up = _upload(client, worker)
        media = [{"kind": "photo", "storage_key": up["storage_key"], "sha256": up["sha256"],
                  "phash": up["sha256"][:16]}]
    payload_hash = compute_payload_hash(
        session["challenge_nonce"], captured_at, lat, lng, [m["sha256"] for m in media]
    )
    signature = base64.b64encode(priv.sign(payload_hash.encode("ascii"))).decode()
    token = json.dumps(
        {"provider": "dev-stub", "nonce": session["challenge_nonce"], "integrity": "pass"}
    )
    body = {
        "capture_session_id": session["id"],
        "attestation_token": token,
        "lat": lat,
        "lng": lng,
        "captured_at": captured_at.isoformat(),
        "payload_hash": payload_hash,
        "payload_signature": signature,
        "media": media,
    }
    return client.post(
        f"/v1/tasks/{task_id}/proof", json=body, headers={"X-User-Id": worker["id"]}
    )


def _post_task(client: httpx.Client, poster_headers: dict, title: str, category: str,
               lat: float, lng: float, price_cents: int) -> dict:
    task = client.post(
        "/v1/tasks",
        json={
            "title": title, "category": category, "lat": lat, "lng": lng,
            "price_cents": price_cents, "tier": "ai_only",
        },
        headers=poster_headers,
    ).json()
    client.post(f"/v1/tasks/{task['id']}/publish", headers=poster_headers).raise_for_status()
    return task


def run(api_url: str, lat: float, lng: float) -> None:
    client = httpx.Client(base_url=api_url, timeout=30.0)

    print("== Act 1: AI agent posts a task — funds escrow up front ==")
    agent = _new_user(client, "poster", "demo-agent")
    ph = {"X-User-Id": agent["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 5_000}, headers=ph).raise_for_status()
    task = _post_task(client, ph, "Photograph the cereal shelf — full aisle",
                       "retail_audit", lat, lng, 500)
    print(f"   task {task['id']} posted — $5.00 escrowed")

    print("\n== Act 2: worker claims, captures an attested proof, gets paid ==")
    worker = _new_user(client, "worker", "demo-worker")
    client.post(
        f"/v1/tasks/{task['id']}/claim", headers={"X-User-Id": worker["id"]}
    ).raise_for_status()
    priv, pub = _keypair()
    session = _open_session(client, task["id"], worker, pub)
    resp = _submit(client, task["id"], worker, session, priv, lat=lat, lng=lng)
    resp.raise_for_status()
    proof = resp.json()
    print(f"   proof {proof['id']} -> status={proof['status']}")
    if proof["status"] == "accepted":
        bal = client.get("/v1/wallet/balance", headers={"X-User-Id": worker["id"]}).json()
        print(f"   PAID instantly — worker balance ${bal['available_cents'] / 100:.2f}")
    accepted_media_sha = proof["media"][0]["sha256"]

    print("\n== Act 3a: fraud beat — GPS 1,400km outside the task's geofence ==")
    task2 = _post_task(client, ph, "Verify the address plate at the main gate",
                        "address_verify", lat, lng, 300)
    fraud_worker = _new_user(client, "worker", "demo-fraud-worker-gps")
    client.post(
        f"/v1/tasks/{task2['id']}/claim", headers={"X-User-Id": fraud_worker["id"]}
    ).raise_for_status()
    priv2, pub2 = _keypair()
    session2 = _open_session(client, task2["id"], fraud_worker, pub2)
    # Honestly signed — but from Delhi, not the task's geofence.
    resp2 = _submit(client, task2["id"], fraud_worker, session2, priv2, lat=28.6139, lng=77.2090)
    resp2.raise_for_status()
    flagged = resp2.json()
    print(f"   proof {flagged['id']} -> status={flagged['status']}")
    print(f"   flag reasons: {flagged['ai_checks'].get('flag_reasons')}")

    print("\n== Act 3b: fraud beat — replaying a photo from Act 2 ==")
    task3 = _post_task(client, ph, "Storefront photo — main entrance signage",
                        "retail_audit", lat, lng, 350)
    fraud_worker2 = _new_user(client, "worker", "demo-fraud-worker-dup")
    client.post(
        f"/v1/tasks/{task3['id']}/claim", headers={"X-User-Id": fraud_worker2["id"]}
    ).raise_for_status()
    priv3, pub3 = _keypair()
    session3 = _open_session(client, task3["id"], fraud_worker2, pub3)
    resp3 = _submit(client, task3["id"], fraud_worker2, session3, priv3, lat=lat, lng=lng,
                     reuse_sha256=accepted_media_sha)
    resp3.raise_for_status()
    duped = resp3.json()
    print(f"   proof {duped['id']} -> status={duped['status']}")
    print(f"   flag reasons: {duped['ai_checks'].get('flag_reasons')}")

    print(
        "\nOpen the dashboard (http://localhost:3000) — Overview / Live proof map / "
        "Review queue reflect all of this live."
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--lat", type=float, default=19.0760)
    parser.add_argument("--lng", type=float, default=72.8777)
    args = parser.parse_args()
    run(args.api, args.lat, args.lng)


if __name__ == "__main__":
    main()
