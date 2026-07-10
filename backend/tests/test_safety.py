from fastapi.testclient import TestClient

from tests.proof_helpers import TASK_LAT, TASK_LNG, api_user
from tests.test_proofs_flow import _claimed_task

BIG_TASK = {
    "title": "Full-store audit — 40 aisles",
    "category": "retail_audit",
    "lat": TASK_LAT,
    "lng": TASK_LNG,
    "price_cents": 5000,  # above the KYB gate
}


def test_kyb_gate_on_expensive_tasks(client: TestClient) -> None:
    poster = api_user(client, "poster")
    hdr = {"X-User-Id": poster["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 10_000}, headers=hdr)
    task = client.post("/v1/tasks", json=BIG_TASK, headers=hdr).json()

    # No KYB → blocked.
    resp = client.post(f"/v1/tasks/{task['id']}/publish", headers=hdr)
    assert resp.status_code == 403
    assert "KYB" in resp.json()["detail"]

    # Submitted but pending → still blocked.
    resp = client.post(
        "/v1/safety/kyb",
        json={"org_name": "Acme Retail Pvt Ltd", "contact_email": "ops@acme.example"},
        headers=hdr,
    )
    assert resp.status_code == 201
    assert resp.json()["status"] == "pending"
    assert client.post(f"/v1/tasks/{task['id']}/publish", headers=hdr).status_code == 403

    # Admin approves → publish goes through.
    admin = api_user(client, "admin")
    admin_hdr = {"X-User-Id": admin["id"]}
    pending = client.get("/v1/review/kyb", headers=admin_hdr).json()
    assert [p["org_name"] for p in pending] == ["Acme Retail Pvt Ltd"]
    resp = client.post(
        f"/v1/review/kyb/{poster['id']}/decision",
        json={"approve": True, "note": "GST registration checks out"},
        headers=admin_hdr,
    )
    assert resp.json()["status"] == "verified"
    assert client.post(f"/v1/tasks/{task['id']}/publish", headers=hdr).status_code == 200


def test_cheap_tasks_skip_kyb(client: TestClient) -> None:
    # The whole existing test suite publishes sub-$20 tasks without KYB;
    # this pins that behaviour explicitly.
    poster = api_user(client, "poster")
    hdr = {"X-User-Id": poster["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 1000}, headers=hdr)
    task = client.post("/v1/tasks", json=dict(BIG_TASK, price_cents=300), headers=hdr).json()
    assert client.post(f"/v1/tasks/{task['id']}/publish", headers=hdr).status_code == 200


def test_worker_report_flow(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    resp = client.post(
        f"/v1/tasks/{task['id']}/report",
        json={"category": "unsafe_location", "details": "No lighting, aggressive dogs at gate."},
        headers={"X-User-Id": worker["id"]},
    )
    assert resp.status_code == 201
    assert resp.json()["status"] == "open"

    admin = api_user(client, "admin")
    reports = client.get(
        "/v1/review/safety-reports", headers={"X-User-Id": admin["id"]}
    ).json()
    assert len(reports) == 1
    assert reports[0]["category"] == "unsafe_location"

    # Not visible to non-admins.
    assert (
        client.get(
            "/v1/review/safety-reports", headers={"X-User-Id": worker["id"]}
        ).status_code
        == 403
    )
