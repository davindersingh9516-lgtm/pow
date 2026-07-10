"""D5: impossible-travel (GPS-history) cross-check and the vision-check wiring
(dev-stub path — the real Anthropic path needs a live API key and is exercised
separately, not in the default test suite)."""

from fastapi.testclient import TestClient

from tests.proof_helpers import TASK_LAT, TASK_LNG, api_user, submit_attested_proof
from tests.test_proofs_flow import _claimed_task


def _second_claimed_task(
    client: TestClient,
    poster: dict,
    worker: dict,
    lat: float = TASK_LAT,
    lng: float = TASK_LNG,
    tier: str = "single_validator",
) -> dict:
    ph = {"X-User-Id": poster["id"]}
    task = client.post(
        "/v1/tasks",
        json={
            "title": "second task",
            "category": "retail_audit",
            "lat": lat,
            "lng": lng,
            "price_cents": 300,
            "tier": tier,
        },
        headers=ph,
    ).json()
    client.post(f"/v1/tasks/{task['id']}/publish", headers=ph)
    client.post(f"/v1/tasks/{task['id']}/claim", headers={"X-User-Id": worker["id"]})
    return task


def test_first_proof_has_no_travel_check(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    resp = submit_attested_proof(client, task, worker)
    travel = resp.json()["ai_checks"]["travel"]
    assert travel["checked"] is False
    assert travel["impossible"] is False


def test_same_worker_same_spot_no_travel_flag(client: TestClient) -> None:
    poster = api_user(client, "poster")
    worker = api_user(client, "worker")
    ph = {"X-User-Id": poster["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 10_000}, headers=ph)

    task1 = _second_claimed_task(client, poster, worker)
    submit_attested_proof(client, task1, worker)

    task2 = _second_claimed_task(client, poster, worker)
    resp = submit_attested_proof(client, task2, worker)
    travel = resp.json()["ai_checks"]["travel"]
    assert travel["checked"] is True
    assert travel["impossible"] is False


def test_impossible_travel_flags_and_routes_to_review(client: TestClient) -> None:
    poster = api_user(client, "poster")
    worker = api_user(client, "worker")
    ph = {"X-User-Id": poster["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 10_000}, headers=ph)

    mumbai = _second_claimed_task(client, poster, worker, lat=TASK_LAT, lng=TASK_LNG)
    r1 = submit_attested_proof(client, mumbai, worker)
    assert r1.status_code == 201

    # Same worker, same instant (fast test execution), but now 1600km away in Delhi —
    # implies thousands of km/h, well past any plausible travel speed.
    delhi = _second_claimed_task(client, poster, worker, lat=28.6139, lng=77.2090, tier="ai_only")
    r2 = submit_attested_proof(client, delhi, worker, lat=28.6139, lng=77.2090)
    body = r2.json()
    assert body["ai_checks"]["travel"]["checked"] is True
    assert body["ai_checks"]["travel"]["impossible"] is True
    assert body["ai_checks"]["all_passed"] is False
    assert body["status"] == "in_validation"  # flagged, not auto-rejected


def test_vision_dev_stub_passes_ai_only_tier(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client, tier="ai_only")
    resp = submit_attested_proof(client, task, worker)
    body = resp.json()
    assert body["ai_checks"]["vision"]["looks_genuine"] is True
    assert body["ai_checks"]["vision"]["matches_task"] is True
    assert body["status"] == "accepted"
