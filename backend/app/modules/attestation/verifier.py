"""Device-integrity verification (threat-model D2).

Real providers (Google Play Integrity, Apple App Attest) verify a signed token that
binds our challenge nonce; they plug in behind the same interface. The dev stub keeps
the exact flow — token → nonce binding → verdict — without external calls, so the
rest of the pipeline is already provider-shaped.
"""

import json
from typing import Protocol

from app.core.config import settings


class AttestationVerifier(Protocol):
    provider: str

    def verify(self, token: str, expected_nonce: str) -> dict: ...


class DevStubVerifier:
    """Token format: JSON {"provider":"dev-stub","nonce":"<challenge>","integrity":"pass"}."""

    provider = "dev-stub"

    def verify(self, token: str, expected_nonce: str) -> dict:
        try:
            parsed = json.loads(token)
        except ValueError:
            return {"provider": self.provider, "valid": False, "reason": "unparseable token"}
        nonce_ok = parsed.get("nonce") == expected_nonce
        integrity_ok = parsed.get("integrity") == "pass"
        return {
            "provider": self.provider,
            "nonce_ok": nonce_ok,
            "integrity_ok": integrity_ok,
            "valid": nonce_ok and integrity_ok,
        }


def get_verifier() -> AttestationVerifier:
    if settings.attestation_provider == "dev-stub":
        if settings.app_env != "dev":
            raise RuntimeError("dev-stub attestation is not allowed outside app_env=dev")
        return DevStubVerifier()
    # play-integrity / app-attest verifiers land here (Phase 1 tail).
    raise NotImplementedError(f"unknown attestation provider: {settings.attestation_provider}")
