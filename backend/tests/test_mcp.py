import pytest
from fastapi.testclient import TestClient

from app.mcp.client import PorwApiError, PorwClient
from tests.proof_helpers import TASK_LAT, TASK_LNG, api_user, submit_attested_proof


@pytest.fixture()
def agent(client: TestClient) -> PorwClient:
    porw = PorwClient(client)
    porw.register_agent("demo-agent")
    return porw


def test_agent_hires_verified_human_end_to_end(client: TestClient, agent: PorwClient) -> None:
    agent.deposit(1000)
    task = agent.post_task(
        title="Photograph the cereal shelf at test store",
        category="retail_audit",
        lat=TASK_LAT,
        lng=TASK_LNG,
        price_cents=300,
        instructions="Focus on the cereal aisle, include price tags",
    )
    assert task["status"] == "open"
    assert task["escrow_status"] == "held"

    # A human worker picks it up and submits attested proof.
    worker = api_user(client, "worker")
    wh = {"X-User-Id": worker["id"]}
    assert client.post(f"/v1/tasks/{task['id']}/claim", headers=wh).status_code == 200
    assert submit_attested_proof(client, task, worker).status_code == 201

    # The agent sees the proof and its verification checks.
    proofs = agent.task_proofs(task["id"])
    assert len(proofs) == 1
    assert proofs[0]["status"] == "in_validation"
    assert proofs[0]["ai_checks"]["all_passed"] is True

    admin = api_user(client, "admin")
    client.post(
        f"/v1/review/proofs/{proofs[0]['id']}/decision",
        json={"action": "approve"},
        headers={"X-User-Id": admin["id"]},
    )

    assert agent.get_task(task["id"])["status"] == "paid"
    assert agent.task_proofs(task["id"])[0]["status"] == "accepted"
    assert agent.balance() == {
        "available_cents": 700,
        "escrow_cents": 0,
        "withdrawable_cents": 700,
        "currency": "USD",
    }


def test_post_task_without_funds_fails_cleanly(agent: PorwClient) -> None:
    with pytest.raises(PorwApiError, match="insufficient"):
        agent.post_task(
            title="Unfunded mapping task",
            category="mapping",
            lat=1.0,
            lng=1.0,
            price_cents=500,
        )


def test_task_proofs_hidden_from_strangers(client: TestClient, agent: PorwClient) -> None:
    agent.deposit(500)
    task = agent.post_task(
        title="Check the address plate",
        category="address_verify",
        lat=19.0,
        lng=72.8,
        price_cents=300,
    )
    stranger = PorwClient(client)
    stranger.register_agent("nosy-agent")
    with pytest.raises(PorwApiError, match="403"):
        stranger.task_proofs(task["id"])


def test_identity_required_before_use(client: TestClient) -> None:
    porw = PorwClient(client)
    with pytest.raises(PorwApiError, match="register_agent"):
        porw.balance()


@pytest.mark.anyio
async def test_mcp_tools_registered() -> None:
    from app.mcp.server import mcp as server

    tools = {t.name for t in await server.list_tools()}
    assert {
        "register_agent",
        "deposit_funds",
        "get_balance",
        "post_task",
        "get_task_status",
        "get_task_proofs",
    } <= tools
