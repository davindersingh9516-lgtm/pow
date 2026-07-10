"""Device-integrity verification (threat-model D2).

Real providers (Google Play Integrity, Apple App Attest) verify a signed token that
binds our challenge nonce; they plug in behind the same interface. The dev stub keeps
the exact flow — token → nonce binding → verdict — without external calls, so the
rest of the pipeline is already provider-shaped.

Verification is STATEFUL for App Attest (enrollment persists a public key + replay
counter on the Device row) so every verifier takes (db, device) even though the
dev-stub and Play Integrity paths are stateless and ignore them.
"""

from typing import Protocol

from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.users.models import Device, DevicePlatform


class AttestationVerifier(Protocol):
    provider: str

    def verify(self, db: Session, device: Device, token: str, expected_nonce: str) -> dict: ...


class DevStubVerifier:
    """Token format: JSON {"provider":"dev-stub","nonce":"<challenge>","integrity":"pass"}."""

    provider = "dev-stub"

    def verify(self, db: Session, device: Device, token: str, expected_nonce: str) -> dict:
        import json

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


def get_verifier(platform: DevicePlatform) -> AttestationVerifier:
    if settings.attestation_provider == "dev-stub":
        if settings.app_env != "dev":
            raise RuntimeError("dev-stub attestation is not allowed outside app_env=dev")
        return DevStubVerifier()

    if settings.attestation_provider == "live":
        if platform == DevicePlatform.ANDROID:
            from app.modules.attestation.providers.play_integrity import PlayIntegrityVerifier

            return PlayIntegrityVerifier()
        if platform == DevicePlatform.IOS:
            from app.modules.attestation.providers.app_attest import AppAttestVerifier

            return AppAttestVerifier()
        raise NotImplementedError(f"no live attestation provider for platform: {platform}")

    raise NotImplementedError(f"unknown attestation provider: {settings.attestation_provider}")
