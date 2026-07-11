"""Builds protocol-correct attested submissions for tests (docs/proof-spec.md).

Uses the same canonical-payload code as the server on purpose: these helpers double
as the reference client implementation until the mobile capture flow ships.
"""

import base64
import hashlib
import json
import uuid
from datetime import UTC, datetime

import httpx
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient

from app.modules.attestation.crypto import compute_payload_hash

TASK_LAT, TASK_LNG = 19.0760, 72.8777  # Mumbai test store


def sha() -> str:
    return hashlib.sha256(uuid.uuid4().bytes).hexdigest()


def api_user(client: TestClient, role: str) -> dict:
    resp = client.post("/v1/users", json={"role": role, "display_name": f"test-{role}"})
    assert resp.status_code == 201
    return resp.json()


def make_keypair() -> tuple[Ed25519PrivateKey, str]:
    priv = Ed25519PrivateKey.generate()
    pub_b64 = base64.b64encode(
        priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    ).decode()
    return priv, pub_b64


def open_session(
    client: TestClient,
    task_id: str,
    worker: dict,
    pub_b64: str,
    fingerprint: str | None = None,
    platform: str = "android",
) -> httpx.Response:
    return client.post(
        f"/v1/tasks/{task_id}/capture-session",
        json={
            "device_fingerprint": fingerprint or sha(),
            "device_platform": platform,
            "device_pubkey": pub_b64,
        },
        headers={"X-User-Id": worker["id"]},
    )


def upload_media(client: TestClient, worker: dict, data: bytes | None = None) -> dict:
    """Actually uploads bytes via POST /v1/media/upload so submit_proof's server-side
    existence+hash check (threat-model D5/D9) has something real on disk to find —
    a bare invented sha256/storage_key is now rejected, on purpose."""
    payload = data if data is not None else uuid.uuid4().bytes
    resp = client.post(
        "/v1/media/upload",
        json={"kind": "photo", "data_b64": base64.b64encode(payload).decode()},
        headers={"X-User-Id": worker["id"]},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def build_submission(
    client: TestClient,
    worker: dict,
    session: dict,
    priv: Ed25519PrivateKey,
    *,
    lat: float = TASK_LAT,
    lng: float = TASK_LNG,
    media: list[dict] | None = None,
    reuse_sha256: str | None = None,
    token_nonce: str | None = None,
    token_integrity: str = "pass",
    sign_key: Ed25519PrivateKey | None = None,
    body_lat_override: float | None = None,
) -> dict:
    captured_at = datetime.now(UTC).replace(microsecond=0)
    if media is None:
        if reuse_sha256 is not None:
            # storage_key is ignored server-side (derived from sha256) — just needs
            # to satisfy the schema's min_length, see proofs/schemas.py MediaIn.
            media = [
                {"kind": "photo", "storage_key": "reused", "sha256": reuse_sha256,
                 "phash": reuse_sha256[:16]}
            ]
        else:
            up = upload_media(client, worker)
            media = [
                {"kind": "photo", "storage_key": up["storage_key"], "sha256": up["sha256"],
                 "phash": up["sha256"][:16]}
            ]
    payload_hash = compute_payload_hash(
        session["challenge_nonce"], captured_at, lat, lng, [m["sha256"] for m in media]
    )
    signature = base64.b64encode(
        (sign_key or priv).sign(payload_hash.encode("ascii"))
    ).decode()
    token = json.dumps(
        {
            "provider": "dev-stub",
            "nonce": token_nonce if token_nonce is not None else session["challenge_nonce"],
            "integrity": token_integrity,
        }
    )
    return {
        "capture_session_id": session["id"],
        "attestation_token": token,
        "lat": body_lat_override if body_lat_override is not None else lat,
        "lng": lng,
        "captured_at": captured_at.isoformat(),
        "payload_hash": payload_hash,
        "payload_signature": signature,
        "media": media,
    }


def submit_attested_proof(
    client: TestClient,
    task: dict,
    worker: dict,
    *,
    lat: float = TASK_LAT,
    lng: float = TASK_LNG,
    fingerprint: str | None = None,
    **build_kwargs,
) -> httpx.Response:
    """Happy-path orchestration: open a session, build a valid submission, post it.
    Keyword overrides (token_integrity, sign_key, ...) inject specific attack shapes."""
    priv, pub = make_keypair()
    resp = open_session(client, task["id"], worker, pub, fingerprint=fingerprint)
    assert resp.status_code == 201, resp.text
    body = build_submission(client, worker, resp.json(), priv, lat=lat, lng=lng, **build_kwargs)
    return client.post(
        f"/v1/tasks/{task['id']}/proof", json=body, headers={"X-User-Id": worker["id"]}
    )
