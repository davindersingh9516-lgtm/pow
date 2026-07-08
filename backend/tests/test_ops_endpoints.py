from fastapi.testclient import TestClient

from tests.proof_helpers import api_user, submit_attested_proof
from tests.test_proofs_flow import _claimed_task


def test_recent_proofs_and_stats(client: TestClient) -> None:
    _poster, worker, task = _claimed_task(client)
    submit_attested_proof(client, task, worker)
    admin = api_user(client, "admin")
    hdr = {"X-User-Id": admin["id"]}

    proofs = client.get("/v1/review/proofs", headers=hdr).json()
    assert len(proofs) == 1
    assert proofs[0]["task_title"] == task["title"]
    assert isinstance(proofs[0]["lat"], float)

    stats = client.get("/v1/review/stats", headers=hdr).json()
    assert stats["proofs_total"] == 1
    assert stats["proofs_in_validation"] == 1
    assert stats["proofs_flagged"] == 0
    assert stats["escrow_held_cents"] == 300


def test_ops_endpoints_admin_only(client: TestClient) -> None:
    worker = api_user(client, "worker")
    hdr = {"X-User-Id": worker["id"]}
    assert client.get("/v1/review/proofs", headers=hdr).status_code == 403
    assert client.get("/v1/review/stats", headers=hdr).status_code == 403
