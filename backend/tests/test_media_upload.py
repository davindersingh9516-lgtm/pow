"""D5 depends on real media bytes existing server-side — /v1/media/upload provides
that (previously only a client-claimed storage_key string existed, with nothing
behind it)."""

import base64
import hashlib

from fastapi.testclient import TestClient

from tests.proof_helpers import api_user


def test_upload_returns_server_computed_hash(client: TestClient) -> None:
    worker = api_user(client, "worker")
    data = b"fake-jpeg-bytes-for-testing"
    resp = client.post(
        "/v1/media/upload",
        json={"kind": "photo", "data_b64": base64.b64encode(data).decode()},
        headers={"X-User-Id": worker["id"]},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["sha256"] == hashlib.sha256(data).hexdigest()
    assert body["storage_key"].endswith(".jpg")


def test_upload_is_content_addressed(client: TestClient) -> None:
    worker = api_user(client, "worker")
    data = b"same-bytes-both-times"
    hdr = {"X-User-Id": worker["id"]}
    body_b64 = base64.b64encode(data).decode()
    r1 = client.post("/v1/media/upload", json={"kind": "photo", "data_b64": body_b64}, headers=hdr)
    r2 = client.post("/v1/media/upload", json={"kind": "photo", "data_b64": body_b64}, headers=hdr)
    assert r1.json()["storage_key"] == r2.json()["storage_key"]


def test_upload_rejects_oversized_media(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("app.core.config.settings.media_max_bytes", 10)
    worker = api_user(client, "worker")
    data = b"x" * 100
    resp = client.post(
        "/v1/media/upload",
        json={"kind": "photo", "data_b64": base64.b64encode(data).decode()},
        headers={"X-User-Id": worker["id"]},
    )
    assert resp.status_code == 409


def test_upload_requires_auth(client: TestClient) -> None:
    resp = client.post(
        "/v1/media/upload",
        json={"kind": "photo", "data_b64": base64.b64encode(b"x").decode()},
    )
    assert resp.status_code == 401
