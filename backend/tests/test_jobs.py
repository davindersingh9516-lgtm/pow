"""Lifecycle jobs — service bodies are tested directly; Celery wrappers are thin."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.attestation import service as attestation_service
from app.modules.attestation.models import CaptureSession, SessionStatus
from app.modules.tasks import service as tasks_service
from app.modules.tasks.models import Task
from tests.proof_helpers import TASK_LAT, TASK_LNG, api_user, make_keypair, open_session
from tests.test_proofs_flow import _claimed_task


def _published_task(client: TestClient) -> tuple[dict, dict]:
    poster = api_user(client, "poster")
    hdr = {"X-User-Id": poster["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 1000}, headers=hdr)
    task = client.post(
        "/v1/tasks",
        json={
            "title": "Storefront photo",
            "category": "retail_audit",
            "lat": TASK_LAT,
            "lng": TASK_LNG,
            "price_cents": 300,
        },
        headers=hdr,
    ).json()
    client.post(f"/v1/tasks/{task['id']}/publish", headers=hdr)
    return poster, task


def test_relist_expired_claims(client: TestClient, db: Session) -> None:
    _poster, worker, task = _claimed_task(client)
    db.execute(
        Task.__table__.update()
        .where(Task.id == task["id"])
        .values(claim_expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    db.commit()

    assert tasks_service.relist_expired_claims(db) == 1
    db.commit()
    task_now = client.get(f"/v1/tasks/{task['id']}").json()
    assert task_now["status"] == "open"
    assert task_now["claimed_by"] is None
    # Fresh claims are untouched on the next run.
    assert (
        client.post(
            f"/v1/tasks/{task['id']}/claim", headers={"X-User-Id": worker["id"]}
        ).status_code
        == 200
    )
    assert tasks_service.relist_expired_claims(db) == 0


def test_expire_open_tasks_refunds_poster(client: TestClient, db: Session) -> None:
    poster, task = _published_task(client)
    db.execute(
        Task.__table__.update()
        .where(Task.id == task["id"])
        .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    db.commit()

    assert tasks_service.expire_open_tasks(db) == 1
    db.commit()
    task_now = client.get(f"/v1/tasks/{task['id']}").json()
    assert task_now["status"] == "expired"
    assert task_now["escrow_status"] == "refunded"
    bal = client.get("/v1/wallet/balance", headers={"X-User-Id": poster["id"]}).json()
    assert bal == {
        "available_cents": 1000,
        "escrow_cents": 0,
        "withdrawable_cents": 1000,
        "currency": "USD",
    }


def test_cancel_open_task_refunds(client: TestClient) -> None:
    poster, task = _published_task(client)
    hdr = {"X-User-Id": poster["id"]}
    resp = client.post(f"/v1/tasks/{task['id']}/cancel", headers=hdr)
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"
    assert resp.json()["escrow_status"] == "refunded"
    bal = client.get("/v1/wallet/balance", headers=hdr).json()
    assert bal["available_cents"] == 1000


def test_cannot_cancel_claimed_task(client: TestClient) -> None:
    poster, _worker, task = _claimed_task(client)
    resp = client.post(
        f"/v1/tasks/{task['id']}/cancel", headers={"X-User-Id": poster["id"]}
    )
    assert resp.status_code == 409


def test_expire_stale_capture_sessions(client: TestClient, db: Session) -> None:
    _poster, worker, task = _claimed_task(client)
    _priv, pub = make_keypair()
    session = open_session(client, task["id"], worker, pub).json()
    db.execute(
        CaptureSession.__table__.update()
        .where(CaptureSession.id == session["id"])
        .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    db.commit()

    assert attestation_service.expire_stale_sessions(db) == 1
    db.commit()
    row = db.get(CaptureSession, session["id"])
    assert row is not None and row.status == SessionStatus.EXPIRED
