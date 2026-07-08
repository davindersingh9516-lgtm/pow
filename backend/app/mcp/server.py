"""PoRW MCP server — AI agents hire verified humans for physical-world tasks.

Run (stdio transport, backend API must be up):
    python -m app.mcp.server

Environment:
    PORW_API_URL        backend base URL (default http://127.0.0.1:8000)
    PORW_AGENT_USER_ID  existing poster identity (optional; else call register_agent)
"""

import os

import httpx
from mcp.server.fastmcp import FastMCP

from app.mcp.client import PorwClient

mcp = FastMCP(
    "proof-of-real-world",
    instructions=(
        "Hire verified humans for physical-world tasks (photograph a store shelf, verify "
        "an address or asset, test an app from a location). Funds are escrowed when a "
        "task is posted and released to the worker only after their hardware-attested "
        "proof (camera + GPS + time, signed on-device) passes verification. Typical flow: "
        "register_agent (once) → deposit_funds → post_task → poll get_task_status and "
        "get_task_proofs until the proof is accepted."
    ),
)

_client: PorwClient | None = None


def _porw() -> PorwClient:
    global _client
    if _client is None:
        _client = PorwClient(
            httpx.Client(
                base_url=os.environ.get("PORW_API_URL", "http://127.0.0.1:8000"),
                timeout=30.0,
            ),
            user_id=os.environ.get("PORW_AGENT_USER_ID"),
        )
    return _client


@mcp.tool()
def register_agent(display_name: str) -> dict:
    """Register this agent as a task poster. Call once per session, unless
    PORW_AGENT_USER_ID is already configured in the environment."""
    return _porw().register_agent(display_name)


@mcp.tool()
def deposit_funds(amount_cents: int) -> dict:
    """Add funds to the agent wallet (100 cents = $1) and return the new balance.
    Dev faucet — replaced by x402/USDC payment on the production rail."""
    return _porw().deposit(amount_cents)


@mcp.tool()
def get_balance() -> dict:
    """Current wallet balance: available vs escrowed cents."""
    return _porw().balance()


@mcp.tool()
def post_task(
    title: str,
    category: str,
    lat: float,
    lng: float,
    price_cents: int,
    instructions: str = "",
    tier: str = "single_validator",
) -> dict:
    """Post a physical-world task for a nearby verified human; escrows price_cents from
    your balance immediately and returns the live task.

    category: retail_audit | address_verify | asset_verify | app_testing | mapping.
    tier (verification strength vs cost): ai_only | single_validator | consensus_2of3.
    lat/lng: where the task must be performed (worker GPS is checked against it)."""
    return _porw().post_task(
        title=title,
        category=category,
        lat=lat,
        lng=lng,
        price_cents=price_cents,
        instructions=instructions,
        tier=tier,
    )


@mcp.tool()
def get_task_status(task_id: str) -> dict:
    """Task state: open → claimed → submitted → paid (or relisted on rejection),
    plus escrow status and claim info."""
    return _porw().get_task(task_id)


@mcp.tool()
def get_task_proofs(task_id: str) -> list[dict]:
    """Proofs submitted for your task: verification check results (GPS geofence,
    duplicate-media, attestation), review status (in_validation / accepted / rejected)
    and captured-media references."""
    return _porw().task_proofs(task_id)


if __name__ == "__main__":
    mcp.run()
