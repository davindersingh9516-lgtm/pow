"""Thin HTTP client the MCP tools drive.

Kept separate from the server so tests can inject a FastAPI TestClient (an
httpx.Client subclass) and exercise the exact logic agents hit, without a network.
"""

from typing import Any

import httpx


class PorwApiError(RuntimeError):
    """Surfaced verbatim to the agent as the tool error message — keep it readable."""


class PorwClient:
    def __init__(self, http: httpx.Client, user_id: str | None = None) -> None:
        self._http = http
        self.user_id = user_id

    def _check(self, resp: httpx.Response) -> Any:
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except ValueError:
                detail = resp.text
            raise PorwApiError(f"PoRW API {resp.status_code}: {detail}")
        return resp.json()

    def _headers(self) -> dict[str, str]:
        if self.user_id is None:
            raise PorwApiError(
                "no agent identity — call register_agent first or set PORW_AGENT_USER_ID"
            )
        return {"X-User-Id": self.user_id}

    def register_agent(self, display_name: str) -> dict:
        user = self._check(
            self._http.post(
                "/v1/users", json={"role": "poster", "display_name": display_name}
            )
        )
        self.user_id = user["id"]
        return user

    def deposit(self, amount_cents: int) -> dict:
        return self._check(
            self._http.post(
                "/v1/wallet/deposit",
                json={"amount_cents": amount_cents},
                headers=self._headers(),
            )
        )

    def balance(self) -> dict:
        return self._check(self._http.get("/v1/wallet/balance", headers=self._headers()))

    def post_task(
        self,
        *,
        title: str,
        category: str,
        lat: float,
        lng: float,
        price_cents: int,
        instructions: str = "",
        tier: str = "single_validator",
    ) -> dict:
        body = {
            "title": title,
            "category": category,
            "lat": lat,
            "lng": lng,
            "price_cents": price_cents,
            "tier": tier,
            "instructions": {"text": instructions, "source": "mcp"},
        }
        task = self._check(self._http.post("/v1/tasks", json=body, headers=self._headers()))
        # Publish immediately: escrow the price so the task goes live for workers.
        return self._check(
            self._http.post(f"/v1/tasks/{task['id']}/publish", headers=self._headers())
        )

    def get_task(self, task_id: str) -> dict:
        return self._check(self._http.get(f"/v1/tasks/{task_id}", headers=self._headers()))

    def task_proofs(self, task_id: str) -> list[dict]:
        return self._check(
            self._http.get(f"/v1/tasks/{task_id}/proofs", headers=self._headers())
        )
