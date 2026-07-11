"""Red-team suite for the attested-capture protocol (threat-model D9, proof-spec §6).

Every test here is a scripted attack; the catch-rate over this suite is a pitch KPI.
"""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.attestation.models import CaptureSession, SessionStatus
from app.modules.users.models import Device
from tests.proof_helpers import (
    api_user,
    build_submission,
    make_keypair,
    open_session,
    sha,
    submit_attested_proof,
)
from tests.test_proofs_flow import _claimed_task


def test_rooted_device_blocked_and_nonce_burned(client: TestClient, db: Session) -> None:
    _poster, worker, task = _claimed_task(client)
    fingerprint = sha()
    resp = submit_attested_proof(
        client, task, worker, fingerprint=fingerprint, token_integrity="fail"
    )
    assert resp.status_code == 409
    assert "attestation" in resp.json()["detail"]

    device = db.execute(
        select(Device).where(Device.fingerprint_sha256 == fingerprint)
    ).scalar_one()
    assert device.attestation_status == "failed"
    session = db.execute(
        select(CaptureSession).where(CaptureSession.task_id == task["id"])
    ).scalar_one()
    assert session.status == SessionStatus.USED  # burned — no second try on this nonce


def test_token_bound_to_wrong_nonce_rejected(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    resp = submit_attested_proof(client, task, worker, token_nonce=sha()[:32])
    assert resp.status_code == 409


def test_gps_tampered_after_signing_rejected(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    # Payload signed for the true (far-away) position, body claims the geofence.
    resp = submit_attested_proof(
        client, task, worker, lat=28.6139, body_lat_override=19.0760
    )
    assert resp.status_code == 409
    assert "hash mismatch" in resp.json()["detail"]


def test_signature_by_wrong_key_rejected(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    attacker_key, _pub = make_keypair()
    resp = submit_attested_proof(client, task, worker, sign_key=attacker_key)
    assert resp.status_code == 409
    assert "signature" in resp.json()["detail"]


def test_session_is_single_use(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    worker_hdr = {"X-User-Id": worker["id"]}
    priv, pub = make_keypair()
    session = open_session(client, task["id"], worker, pub).json()

    body = build_submission(client, worker, session, priv)
    assert (
        client.post(f"/v1/tasks/{task['id']}/proof", json=body, headers=worker_hdr).status_code
        == 201
    )
    # Admin sends it back for a retake — task is claimable for submission again...
    admin = api_user(client, "admin")
    proof_id = client.get(f"/v1/tasks/{task['id']}/proofs", headers=admin_hdr(admin)).json()[0][
        "id"
    ]
    client.post(
        f"/v1/review/proofs/{proof_id}/decision",
        json={"action": "resubmit"},
        headers=admin_hdr(admin),
    )
    # ...but replaying the ORIGINAL session (fresh media, valid signature) must fail.
    replay = build_submission(client, worker, session, priv)
    resp = client.post(f"/v1/tasks/{task['id']}/proof", json=replay, headers=worker_hdr)
    assert resp.status_code == 409
    assert "not usable" in resp.json()["detail"]


def test_expired_session_rejected(client: TestClient, db: Session) -> None:
    _poster, worker, task = _claimed_task(client)
    priv, pub = make_keypair()
    session = open_session(client, task["id"], worker, pub).json()
    db.execute(
        CaptureSession.__table__.update()
        .where(CaptureSession.id == session["id"])
        .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    db.commit()
    body = build_submission(client, worker, session, priv)
    resp = client.post(
        f"/v1/tasks/{task['id']}/proof", json=body, headers={"X-User-Id": worker["id"]}
    )
    assert resp.status_code == 409
    assert "expired" in resp.json()["detail"]


def test_superseded_session_unusable(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    priv, pub = make_keypair()
    fingerprint = sha()
    old = open_session(client, task["id"], worker, pub, fingerprint=fingerprint).json()
    # Re-issuing supersedes the old nonce — a capture pre-staged against it is dead.
    open_session(client, task["id"], worker, pub, fingerprint=fingerprint)
    body = build_submission(client, worker, old, priv)
    resp = client.post(
        f"/v1/tasks/{task['id']}/proof", json=body, headers={"X-User-Id": worker["id"]}
    )
    assert resp.status_code == 409


def test_device_key_pinning(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    fingerprint = sha()
    _priv1, pub1 = make_keypair()
    first = open_session(client, task["id"], worker, pub1, fingerprint=fingerprint)
    assert first.status_code == 201
    # Same fingerprint, different key = stolen-fingerprint attempt.
    _priv2, pub2 = make_keypair()
    resp = open_session(client, task["id"], worker, pub2, fingerprint=fingerprint)
    assert resp.status_code == 403


def admin_hdr(admin: dict) -> dict:
    return {"X-User-Id": admin["id"]}
