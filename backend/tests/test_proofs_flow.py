import hashlib
import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient

TASK_LAT, TASK_LNG = 19.0760, 72.8777  # Mumbai test store


def _sha() -> str:
    return hashlib.sha256(uuid.uuid4().bytes).hexdigest()


def _user(client: TestClient, role: str) -> dict:
    resp = client.post("/v1/users", json={"role": role, "display_name": f"test-{role}"})
    assert resp.status_code == 201
    return resp.json()


def _proof_body(lat: float = TASK_LAT, lng: float = TASK_LNG, **overrides) -> dict:
    body = {
        "lat": lat,
        "lng": lng,
        "captured_at": datetime.now(UTC).isoformat(),
        "challenge_nonce": "nonce-" + _sha()[:16],
        "payload_hash": _sha(),
        "payload_signature": "sig-" + _sha(),
        "device_fingerprint": _sha(),
        "device_platform": "android",
        "attestation_verdict": {"stub": True},
        "media": [
            {
                "kind": "photo",
                "storage_key": "dev/shelf-1.jpg",
                "sha256": _sha(),
                "phash": _sha()[:16],
            }
        ],
    }
    body.update(overrides)
    return body


def _claimed_task(client: TestClient, tier: str = "single_validator") -> tuple[dict, dict, dict]:
    """Returns (poster, worker, task) with task published and claimed."""
    poster = _user(client, "poster")
    worker = _user(client, "worker")
    hdr = {"X-User-Id": poster["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 1000}, headers=hdr)
    task = client.post(
        "/v1/tasks",
        json={
            "title": "Photograph shelf at test store",
            "category": "retail_audit",
            "lat": TASK_LAT,
            "lng": TASK_LNG,
            "price_cents": 300,
            "tier": tier,
        },
        headers=hdr,
    ).json()
    assert client.post(f"/v1/tasks/{task['id']}/publish", headers=hdr).status_code == 200
    assert (
        client.post(
            f"/v1/tasks/{task['id']}/claim", headers={"X-User-Id": worker["id"]}
        ).status_code
        == 200
    )
    return poster, worker, task


def test_submit_review_approve_pays_worker(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    worker_hdr = {"X-User-Id": worker["id"]}

    resp = client.post(f"/v1/tasks/{task['id']}/proof", json=_proof_body(), headers=worker_hdr)
    assert resp.status_code == 201
    proof = resp.json()
    assert proof["status"] == "in_validation"  # single_validator tier → human review
    assert proof["ai_checks"]["all_passed"] is True

    admin = _user(client, "admin")
    admin_hdr = {"X-User-Id": admin["id"]}
    queue = client.get("/v1/review/queue", headers=admin_hdr).json()
    assert [p["id"] for p in queue] == [proof["id"]]

    resp = client.post(
        f"/v1/review/proofs/{proof['id']}/decision",
        json={"action": "approve", "note": "clean capture"},
        headers=admin_hdr,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "accepted"

    # Worker got the 55% tier share; task is paid out.
    bal = client.get("/v1/wallet/balance", headers=worker_hdr).json()
    assert bal["available_cents"] == 165
    task_now = client.get(f"/v1/tasks/{task['id']}").json()
    assert task_now["status"] == "paid"
    assert task_now["escrow_status"] == "released"


def test_ai_only_tier_auto_accepts(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client, tier="ai_only")
    worker_hdr = {"X-User-Id": worker["id"]}
    resp = client.post(f"/v1/tasks/{task['id']}/proof", json=_proof_body(), headers=worker_hdr)
    assert resp.status_code == 201
    assert resp.json()["status"] == "accepted"
    # 60% share on the AI-only tier, no human in the loop.
    bal = client.get("/v1/wallet/balance", headers=worker_hdr).json()
    assert bal["available_cents"] == 180


def test_gps_outside_radius_goes_to_review_even_on_ai_tier(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client, tier="ai_only")
    resp = client.post(
        f"/v1/tasks/{task['id']}/proof",
        json=_proof_body(lat=28.6139, lng=77.2090),  # Delhi ≠ Mumbai geofence
        headers={"X-User-Id": worker["id"]},
    )
    assert resp.status_code == 201
    proof = resp.json()
    assert proof["ai_checks"]["gps_within_radius"] is False
    assert proof["status"] == "in_validation"  # flagged → human review, never auto-reject


def test_replayed_payload_hash_rejected(client: TestClient) -> None:
    _p1, worker1, task1 = _claimed_task(client)
    _p2, worker2, task2 = _claimed_task(client)
    body = _proof_body()
    assert (
        client.post(
            f"/v1/tasks/{task1['id']}/proof", json=body, headers={"X-User-Id": worker1["id"]}
        ).status_code
        == 201
    )
    # Same signed payload against another task = replay (threat-model T4).
    resp = client.post(
        f"/v1/tasks/{task2['id']}/proof", json=body, headers={"X-User-Id": worker2["id"]}
    )
    assert resp.status_code == 409


def test_reject_relists_task_and_keeps_escrow(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    proof = client.post(
        f"/v1/tasks/{task['id']}/proof", json=_proof_body(), headers={"X-User-Id": worker["id"]}
    ).json()
    admin = _user(client, "admin")
    resp = client.post(
        f"/v1/review/proofs/{proof['id']}/decision",
        json={"action": "reject", "note": "wrong shelf"},
        headers={"X-User-Id": admin["id"]},
    )
    assert resp.status_code == 200
    task_now = client.get(f"/v1/tasks/{task['id']}").json()
    # Relisted for another worker; poster is owed fulfilment, so escrow stays held.
    assert task_now["status"] == "open"
    assert task_now["claimed_by"] is None
    assert task_now["escrow_status"] == "held"
    assert client.get(
        "/v1/wallet/balance", headers={"X-User-Id": worker["id"]}
    ).json()["available_cents"] == 0


def test_resubmit_allows_exactly_one_retry(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    worker_hdr = {"X-User-Id": worker["id"]}
    admin = _user(client, "admin")
    admin_hdr = {"X-User-Id": admin["id"]}

    proof1 = client.post(
        f"/v1/tasks/{task['id']}/proof", json=_proof_body(), headers=worker_hdr
    ).json()
    resp = client.post(
        f"/v1/review/proofs/{proof1['id']}/decision",
        json={"action": "resubmit", "note": "blurry, retake"},
        headers=admin_hdr,
    )
    assert resp.json()["status"] == "resubmit_requested"
    assert client.get(f"/v1/tasks/{task['id']}").json()["status"] == "claimed"

    proof2 = client.post(
        f"/v1/tasks/{task['id']}/proof", json=_proof_body(), headers=worker_hdr
    )
    assert proof2.status_code == 201

    # A second resubmit request hits the one-retry cap (blueprint §6).
    client.post(
        f"/v1/review/proofs/{proof2.json()['id']}/decision",
        json={"action": "resubmit"},
        headers=admin_hdr,
    )
    resp = client.post(f"/v1/tasks/{task['id']}/proof", json=_proof_body(), headers=worker_hdr)
    assert resp.status_code == 409


def test_review_queue_is_admin_only(client: TestClient) -> None:
    worker = _user(client, "worker")
    resp = client.get("/v1/review/queue", headers={"X-User-Id": worker["id"]})
    assert resp.status_code == 403


def test_only_claimer_can_submit(client: TestClient) -> None:
    _poster, _worker, task = _claimed_task(client)
    intruder = _user(client, "worker")
    resp = client.post(
        f"/v1/tasks/{task['id']}/proof",
        json=_proof_body(),
        headers={"X-User-Id": intruder["id"]},
    )
    assert resp.status_code == 409
