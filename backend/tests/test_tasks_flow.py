from fastapi.testclient import TestClient

TASK_BODY = {
    "title": "Photograph shelf at test store",
    "category": "retail_audit",
    "lat": 19.0760,
    "lng": 72.8777,
    "price_cents": 300,
}


def _user(client: TestClient, role: str) -> dict:
    resp = client.post("/v1/users", json={"role": role, "display_name": f"test-{role}"})
    assert resp.status_code == 201
    return resp.json()


def test_task_lifecycle_end_to_end(client: TestClient) -> None:
    poster = _user(client, "poster")
    worker = _user(client, "worker")
    poster_hdr = {"X-User-Id": poster["id"]}
    worker_hdr = {"X-User-Id": worker["id"]}

    # Poster funds their wallet (dev faucet).
    resp = client.post("/v1/wallet/deposit", json={"amount_cents": 1000}, headers=poster_hdr)
    assert resp.status_code == 200
    assert resp.json()["available_cents"] == 1000

    # Create → draft, unfunded.
    resp = client.post("/v1/tasks", json=TASK_BODY, headers=poster_hdr)
    assert resp.status_code == 201
    task = resp.json()
    assert task["status"] == "draft"
    assert task["escrow_status"] == "unfunded"
    assert (round(task["lat"], 4), round(task["lng"], 4)) == (19.0760, 72.8777)

    # Publish → open, escrow held, balance moved.
    resp = client.post(f"/v1/tasks/{task['id']}/publish", headers=poster_hdr)
    assert resp.status_code == 200
    assert resp.json()["status"] == "open"
    assert resp.json()["escrow_status"] == "held"
    bal = client.get("/v1/wallet/balance", headers=poster_hdr).json()
    assert bal == {
        "available_cents": 700,
        "escrow_cents": 300,
        "withdrawable_cents": 700,
        "currency": "USD",
    }

    # Worker claims → claimed with expiry set.
    resp = client.post(f"/v1/tasks/{task['id']}/claim", headers=worker_hdr)
    assert resp.status_code == 200
    assert resp.json()["status"] == "claimed"
    assert resp.json()["claimed_by"] == worker["id"]
    assert resp.json()["claim_expires_at"] is not None

    # Second worker loses the claim race deterministically.
    worker2 = _user(client, "worker")
    resp = client.post(f"/v1/tasks/{task['id']}/claim", headers={"X-User-Id": worker2["id"]})
    assert resp.status_code == 409


def test_publish_without_funds_is_409(client: TestClient) -> None:
    poster = _user(client, "poster")
    hdr = {"X-User-Id": poster["id"]}
    task = client.post("/v1/tasks", json=TASK_BODY, headers=hdr).json()
    resp = client.post(f"/v1/tasks/{task['id']}/publish", headers=hdr)
    assert resp.status_code == 409
    # Task stays draft — nothing half-published.
    assert client.get(f"/v1/tasks/{task['id']}").json()["status"] == "draft"


def test_worker_cannot_post_tasks(client: TestClient) -> None:
    worker = _user(client, "worker")
    resp = client.post("/v1/tasks", json=TASK_BODY, headers={"X-User-Id": worker["id"]})
    assert resp.status_code == 403


def test_poster_cannot_claim_own_task(client: TestClient) -> None:
    poster = _user(client, "poster")
    hdr = {"X-User-Id": poster["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 1000}, headers=hdr)
    task = client.post("/v1/tasks", json=TASK_BODY, headers=hdr).json()
    client.post(f"/v1/tasks/{task['id']}/publish", headers=hdr)
    resp = client.post(f"/v1/tasks/{task['id']}/claim", headers=hdr)
    # Poster role can't claim (role gate fires before self-claim guard).
    assert resp.status_code == 403


def test_banned_category_rejected_at_edge(client: TestClient) -> None:
    poster = _user(client, "poster")
    body = dict(TASK_BODY, category="follow_this_person")
    resp = client.post("/v1/tasks", json=body, headers={"X-User-Id": poster["id"]})
    assert resp.status_code == 422  # not in the TaskCategory whitelist (blueprint §6)
