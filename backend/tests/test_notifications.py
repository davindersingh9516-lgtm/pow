import pytest
from fastapi.testclient import TestClient

from tests.proof_helpers import api_user, submit_attested_proof
from tests.test_proofs_flow import _claimed_task


@pytest.fixture()
def sent(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str, str]]:
    captured: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        "app.modules.notifications.service._enqueue",
        lambda token, title, body, data: captured.append((token, title, body)),
    )
    return captured


def test_worker_notified_on_payment(client: TestClient, sent: list) -> None:
    _poster, worker, task = _claimed_task(client)
    resp = client.put(
        "/v1/notifications/token",
        json={"token": "ExponentPushToken[test-1]", "platform": "android"},
        headers={"X-User-Id": worker["id"]},
    )
    assert resp.status_code == 204

    proof = submit_attested_proof(client, task, worker).json()
    admin = api_user(client, "admin")
    client.post(
        f"/v1/review/proofs/{proof['id']}/decision",
        json={"action": "approve"},
        headers={"X-User-Id": admin["id"]},
    )

    assert len(sent) == 1
    token, title, _body = sent[0]
    assert token == "ExponentPushToken[test-1]"
    assert "Payment released" in title


def test_no_token_means_no_push_and_no_error(client: TestClient, sent: list) -> None:
    _poster, worker, task = _claimed_task(client)
    proof = submit_attested_proof(client, task, worker).json()
    admin = api_user(client, "admin")
    resp = client.post(
        f"/v1/review/proofs/{proof['id']}/decision",
        json={"action": "reject"},
        headers={"X-User-Id": admin["id"]},
    )
    assert resp.status_code == 200  # business flow unaffected
    assert sent == []


def test_token_upsert(client: TestClient) -> None:
    worker = api_user(client, "worker")
    hdr = {"X-User-Id": worker["id"]}
    body = {"token": "ExponentPushToken[a]", "platform": "android"}
    assert client.put("/v1/notifications/token", json=body, headers=hdr).status_code == 204
    body["token"] = "ExponentPushToken[b]"
    assert client.put("/v1/notifications/token", json=body, headers=hdr).status_code == 204
