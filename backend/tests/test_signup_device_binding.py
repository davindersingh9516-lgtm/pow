"""D2/T6: device fingerprint binding at signup, not just first capture session."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.users.models import Device
from tests.proof_helpers import make_keypair, sha


def test_signup_binds_device_immediately(client: TestClient, db: Session) -> None:
    _priv, pub = make_keypair()
    fingerprint = sha()
    resp = client.post(
        "/v1/users",
        json={
            "role": "worker",
            "display_name": "test",
            "device": {"fingerprint": fingerprint, "platform": "android", "pubkey": pub},
        },
    )
    assert resp.status_code == 201
    worker_id = resp.json()["id"]

    device = db.execute(
        Device.__table__.select().where(Device.fingerprint_sha256 == fingerprint)
    ).mappings().one()
    assert str(device["user_id"]) == worker_id
    assert device["pubkey"] == pub


def test_signup_without_device_still_works(client: TestClient) -> None:
    # Posters/admins have no device identity — device is optional.
    resp = client.post("/v1/users", json={"role": "poster", "display_name": "acme"})
    assert resp.status_code == 201


def test_signup_device_key_pinned_against_later_session(client: TestClient) -> None:
    """A device bound at signup can't have its key silently swapped when it later
    opens a capture session with the same fingerprint."""
    from tests.proof_helpers import TASK_LAT, TASK_LNG, api_user, open_session

    priv1, pub1 = make_keypair()
    fingerprint = sha()
    signup = client.post(
        "/v1/users",
        json={
            "role": "worker",
            "display_name": "test",
            "device": {"fingerprint": fingerprint, "platform": "android", "pubkey": pub1},
        },
    )
    worker = signup.json()

    poster = api_user(client, "poster")
    ph = {"X-User-Id": poster["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 1000}, headers=ph)
    task = client.post(
        "/v1/tasks",
        json={
            "title": "test task",
            "category": "retail_audit",
            "lat": TASK_LAT,
            "lng": TASK_LNG,
            "price_cents": 300,
        },
        headers=ph,
    ).json()
    client.post(f"/v1/tasks/{task['id']}/publish", headers=ph)
    client.post(f"/v1/tasks/{task['id']}/claim", headers={"X-User-Id": worker["id"]})

    _priv2, pub2 = make_keypair()
    resp = open_session(client, task["id"], worker, pub2, fingerprint=fingerprint)
    assert resp.status_code == 403
