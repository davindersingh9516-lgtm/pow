from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.tasks.models import Task
from tests.proof_helpers import api_user, submit_attested_proof
from tests.test_proofs_flow import _claimed_task


def _paid_task(client: TestClient) -> tuple[dict, dict, dict, dict]:
    """Full happy path to PAID; returns (poster, worker, task, admin)."""
    poster, worker, task = _claimed_task(client)
    proof = submit_attested_proof(client, task, worker).json()
    admin = api_user(client, "admin")
    resp = client.post(
        f"/v1/review/proofs/{proof['id']}/decision",
        json={"action": "approve"},
        headers={"X-User-Id": admin["id"]},
    )
    assert resp.json()["status"] == "accepted"
    return poster, worker, task, admin


def _balance(client: TestClient, user: dict) -> int:
    return client.get("/v1/wallet/balance", headers={"X-User-Id": user["id"]}).json()[
        "available_cents"
    ]


def test_dispute_refund_reverses_everything(client: TestClient) -> None:
    poster, worker, task, admin = _paid_task(client)
    hdr = {"X-User-Id": poster["id"]}
    assert _balance(client, poster) == 700  # 1000 deposit - 300 paid out
    assert _balance(client, worker) == 165

    resp = client.post(
        f"/v1/tasks/{task['id']}/dispute",
        json={"reason": "Photo shows the wrong storefront entirely."},
        headers=hdr,
    )
    assert resp.status_code == 201
    dispute = resp.json()
    assert dispute["status"] == "open"
    assert dispute["fee_cents"] == 50  # max(50, 10% of 300)
    assert _balance(client, poster) == 650  # fee held
    assert client.get(f"/v1/tasks/{task['id']}").json()["status"] == "disputed"

    queue = client.get("/v1/review/disputes", headers={"X-User-Id": admin["id"]}).json()
    assert [d["id"] for d in queue] == [dispute["id"]]

    resp = client.post(
        f"/v1/review/disputes/{dispute['id']}/resolve",
        json={"outcome": "refund_poster", "note": "verified: wrong location"},
        headers={"X-User-Id": admin["id"]},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "resolved_refunded"

    # Poster fully restored (price + fee back); worker clawed back to zero.
    assert _balance(client, poster) == 1000
    assert _balance(client, worker) == 0
    task_now = client.get(f"/v1/tasks/{task['id']}").json()
    assert task_now["status"] == "rejected"
    assert task_now["escrow_status"] == "refunded"


def test_dispute_upheld_keeps_payment_and_fee(client: TestClient) -> None:
    poster, worker, task, admin = _paid_task(client)
    dispute = client.post(
        f"/v1/tasks/{task['id']}/dispute",
        json={"reason": "I just don't like the framing of it."},
        headers={"X-User-Id": poster["id"]},
    ).json()
    resp = client.post(
        f"/v1/review/disputes/{dispute['id']}/resolve",
        json={"outcome": "uphold_proof", "note": "proof matches the brief"},
        headers={"X-User-Id": admin["id"]},
    )
    assert resp.json()["status"] == "resolved_upheld"
    assert _balance(client, worker) == 165  # payment stands
    assert _balance(client, poster) == 650  # fee forfeited
    assert client.get(f"/v1/tasks/{task['id']}").json()["status"] == "paid"


def test_dispute_window_closes_after_72h(client: TestClient, db: Session) -> None:
    poster, _worker, task, _admin = _paid_task(client)
    db.execute(
        Task.__table__.update()
        .where(Task.id == task["id"])
        .values(paid_at=datetime.now(UTC) - timedelta(hours=73))
    )
    db.commit()
    resp = client.post(
        f"/v1/tasks/{task['id']}/dispute",
        json={"reason": "Way too late to complain about this."},
        headers={"X-User-Id": poster["id"]},
    )
    assert resp.status_code == 409
    assert "window" in resp.json()["detail"]


def test_only_paid_tasks_disputable(client: TestClient) -> None:
    poster, _worker, task = _claimed_task(client)
    resp = client.post(
        f"/v1/tasks/{task['id']}/dispute",
        json={"reason": "Disputing before any proof exists."},
        headers={"X-User-Id": poster["id"]},
    )
    assert resp.status_code == 409


def test_stranger_cannot_dispute(client: TestClient) -> None:
    _poster, _worker, task, _admin = _paid_task(client)
    stranger = api_user(client, "poster")
    resp = client.post(
        f"/v1/tasks/{task['id']}/dispute",
        json={"reason": "Not even my task but here we are."},
        headers={"X-User-Id": stranger["id"]},
    )
    assert resp.status_code == 403
