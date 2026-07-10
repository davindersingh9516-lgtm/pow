"""Google Play Integrity API (Android) — threat-model D2.

Verifies a `PlayIntegrityToken` (obtained on-device via the Play Integrity SDK,
requested WITH our challenge nonce) against Google's servers, via the "Classic"
decodeIntegrityToken REST endpoint. Auth is a service-account JWT-bearer OAuth2
exchange (RFC 7523) — no google-auth/google-api-python-client dependency needed,
just PyJWT + httpx.

Setup (production): create a Google Cloud service account with the Play Integrity
API enabled and linked to the Play Console app; set GOOGLE_PLAY_PACKAGE_NAME and
GOOGLE_SERVICE_ACCOUNT_JSON_PATH (path to the downloaded key file) in the env.

This code has NOT been exercised against a real Google-issued token in this
environment (no live service account was available) — the OAuth2 JWT-bearer flow
and the decodeIntegrityToken response parsing are implemented per Google's
published API contract, but field-verification against a real project is
required before trusting this in production. See docs/attestation-providers.md.
"""

import json
import time
from pathlib import Path

import httpx
import jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.users.models import Device

TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 (public endpoint, not a secret)
SCOPE = "https://www.googleapis.com/auth/playintegrity"
# Ordered strongest-to-weakest; index of the configured minimum verdict sets the bar.
VERDICT_STRENGTH = [
    "MEETS_STRONG_INTEGRITY",
    "MEETS_DEVICE_INTEGRITY",
    "MEETS_BASIC_INTEGRITY",
    "MEETS_VIRTUAL_INTEGRITY",
]


class PlayIntegrityConfigError(RuntimeError):
    pass


def _service_account_credentials() -> dict:
    if not settings.google_service_account_json_path:
        raise PlayIntegrityConfigError(
            "GOOGLE_SERVICE_ACCOUNT_JSON_PATH not set — required for play-integrity provider"
        )
    path = Path(settings.google_service_account_json_path)
    if not path.exists():
        raise PlayIntegrityConfigError(f"service account key not found: {path}")
    return json.loads(path.read_text())


def _fetch_access_token() -> str:
    creds = _service_account_credentials()
    now = int(time.time())
    claims = {
        "iss": creds["client_email"],
        "scope": SCOPE,
        "aud": TOKEN_URL,
        "iat": now,
        "exp": now + 3600,
    }
    assertion = jwt.encode(claims, creds["private_key"], algorithm="RS256")
    resp = httpx.post(
        TOKEN_URL,
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion,
        },
        timeout=10.0,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def _verdict_meets_bar(verdicts: list[str], minimum: str) -> bool:
    if minimum not in VERDICT_STRENGTH:
        return False
    bar = VERDICT_STRENGTH.index(minimum)
    return any(v in VERDICT_STRENGTH and VERDICT_STRENGTH.index(v) <= bar for v in verdicts)


class PlayIntegrityVerifier:
    provider = "play-integrity"

    def verify(self, db: Session, device: Device, token: str, expected_nonce: str) -> dict:
        if not settings.google_play_package_name:
            raise PlayIntegrityConfigError(
                "GOOGLE_PLAY_PACKAGE_NAME not set — required for play-integrity provider"
            )
        access_token = _fetch_access_token()
        url = (
            "https://playintegrity.googleapis.com/v1/"
            f"{settings.google_play_package_name}:decodeIntegrityToken"
        )
        resp = httpx.post(
            url,
            json={"integrity_token": token},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10.0,
        )
        if resp.status_code >= 400:
            return {
                "provider": self.provider,
                "valid": False,
                "reason": f"Play Integrity API error {resp.status_code}: {resp.text[:500]}",
            }
        payload = resp.json().get("tokenPayloadExternal", {})
        request_details = payload.get("requestDetails", {})
        app_integrity = payload.get("appIntegrity", {})
        device_integrity = payload.get("deviceIntegrity", {})

        nonce_ok = request_details.get("nonce") == expected_nonce
        app_ok = app_integrity.get("appRecognitionVerdict") == "PLAY_RECOGNIZED"
        verdicts = device_integrity.get("deviceRecognitionVerdict", [])
        device_ok = _verdict_meets_bar(verdicts, settings.play_integrity_min_verdict)

        return {
            "provider": self.provider,
            "nonce_ok": nonce_ok,
            "app_recognized": app_ok,
            "device_verdicts": verdicts,
            "device_meets_bar": device_ok,
            "valid": nonce_ok and app_ok and device_ok,
        }
