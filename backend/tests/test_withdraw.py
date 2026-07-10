"""D8: KYC-gated, velocity-limited, hold-window-respecting withdrawal."""

from fastapi.testclient import TestClient

from tests.proof_helpers import api_user


def _verified_worker(client: TestClient) -> dict:
    worker = api_user(client, "worker")
    hdr = {"X-User-Id": worker["id"]}
    client.post(
        "/v1/users/kyc",
        json={
            "full_name": "Test Worker",
            "id_document_type": "aadhaar",
            "id_document_reference": "1234-5678-9012",
        },
        headers=hdr,
    )
    admin = api_user(client, "admin")
    resp = client.post(
        f"/v1/review/kyc/{worker['id']}/decision",
        json={"approve": True, "note": "doc checks out"},
        headers={"X-User-Id": admin["id"]},
    )
    assert resp.json()["status"] == "verified"
    return worker


def test_withdraw_blocked_without_kyc(client: TestClient) -> None:
    worker = api_user(client, "worker")
    hdr = {"X-User-Id": worker["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 1000}, headers=hdr)
    resp = client.post("/v1/wallet/withdraw", json={"amount_cents": 500}, headers=hdr)
    assert resp.status_code == 403
    assert "KYC" in resp.json()["detail"]


def test_kyc_pending_still_blocks_withdrawal(client: TestClient) -> None:
    worker = api_user(client, "worker")
    hdr = {"X-User-Id": worker["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 1000}, headers=hdr)
    client.post(
        "/v1/users/kyc",
        json={"full_name": "X", "id_document_type": "passport", "id_document_reference": "P1"},
        headers=hdr,
    )
    resp = client.post("/v1/wallet/withdraw", json={"amount_cents": 500}, headers=hdr)
    assert resp.status_code == 403


def test_successful_withdrawal_from_deposited_funds(client: TestClient) -> None:
    worker = _verified_worker(client)
    hdr = {"X-User-Id": worker["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 1000}, headers=hdr)
    resp = client.post("/v1/wallet/withdraw", json={"amount_cents": 400}, headers=hdr)
    assert resp.status_code == 200
    body = resp.json()
    assert body["available_cents"] == 600
    assert body["withdrawable_cents"] == 600


def test_below_minimum_withdrawal_rejected(client: TestClient) -> None:
    worker = _verified_worker(client)
    hdr = {"X-User-Id": worker["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 1000}, headers=hdr)
    resp = client.post("/v1/wallet/withdraw", json={"amount_cents": 10}, headers=hdr)
    assert resp.status_code == 409
    assert "minimum" in resp.json()["detail"]


def test_insufficient_withdrawable_balance_rejected(client: TestClient) -> None:
    worker = _verified_worker(client)
    hdr = {"X-User-Id": worker["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 200}, headers=hdr)
    resp = client.post("/v1/wallet/withdraw", json={"amount_cents": 500}, headers=hdr)
    assert resp.status_code == 409


def test_recently_released_escrow_is_held(client: TestClient) -> None:
    """The 72h payout hold: a JUST-released payout is not immediately withdrawable,
    even though it's part of `available_cents`."""
    from tests.proof_helpers import submit_attested_proof
    from tests.test_proofs_flow import _claimed_task

    _poster, worker, task = _claimed_task(client, tier="ai_only")
    # KYC the worker after claiming (order doesn't matter for KYC itself).
    hdr = {"X-User-Id": worker["id"]}
    kyc_resp = client.post(
        "/v1/users/kyc",
        json={
            "full_name": "Jane Worker",
            "id_document_type": "pan",
            "id_document_reference": "ABCDE1234F",
        },
        headers=hdr,
    )
    assert kyc_resp.status_code == 201, kyc_resp.text
    admin = api_user(client, "admin")
    decision_resp = client.post(
        f"/v1/review/kyc/{worker['id']}/decision",
        json={"approve": True},
        headers={"X-User-Id": admin["id"]},
    )
    assert decision_resp.status_code == 200 and decision_resp.json()["status"] == "verified"

    resp = submit_attested_proof(client, task, worker)
    assert resp.status_code == 201
    assert resp.json()["status"] == "accepted"  # ai_only tier auto-pays

    bal = client.get("/v1/wallet/balance", headers=hdr).json()
    assert bal["available_cents"] == 180  # 60% of 300
    assert bal["withdrawable_cents"] == 0  # just released — held for 72h

    resp = client.post("/v1/wallet/withdraw", json={"amount_cents": 100}, headers=hdr)
    assert resp.status_code == 409


def test_velocity_count_limit(client: TestClient) -> None:
    worker = _verified_worker(client)
    hdr = {"X-User-Id": worker["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 10_000}, headers=hdr)
    for _ in range(3):
        assert (
            client.post(
                "/v1/wallet/withdraw", json={"amount_cents": 100}, headers=hdr
            ).status_code
            == 200
        )
    resp = client.post("/v1/wallet/withdraw", json={"amount_cents": 100}, headers=hdr)
    assert resp.status_code == 409
    assert "velocity" in resp.json()["detail"]


def test_velocity_amount_limit(client: TestClient) -> None:
    worker = _verified_worker(client)
    hdr = {"X-User-Id": worker["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 100_000}, headers=hdr)
    resp = client.post("/v1/wallet/withdraw", json={"amount_cents": 50_001}, headers=hdr)
    assert resp.status_code == 409
    assert "limit" in resp.json()["detail"]
