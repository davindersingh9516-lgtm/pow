"""Play Integrity verdict-parsing/policy logic (threat-model D2). The OAuth2
token exchange and the actual Google API call are mocked — those need a real
Google Cloud service account to test against a live endpoint (see
providers/play_integrity.py's module docstring); this proves OUR parsing and
"does this verdict meet the configured bar" policy logic is correct."""

import json

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import settings
from app.modules.attestation.providers.play_integrity import (
    PlayIntegrityConfigError,
    PlayIntegrityVerifier,
    _verdict_meets_bar,
)

# A throwaway RSA key generated fresh for this test module — exercises the
# JWT-signing code path locally; never sent anywhere real.
_TEST_RSA_KEY_PEM = (
    rsa.generate_private_key(public_exponent=65537, key_size=2048)
    .private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    .decode()
)


@pytest.fixture(autouse=True)
def _configure(monkeypatch: pytest.MonkeyPatch, tmp_path):
    key_file = tmp_path / "sa.json"
    key_file.write_text(
        json.dumps(
            {
                "client_email": "test@test-project.iam.gserviceaccount.com",
                "private_key": _TEST_RSA_KEY_PEM,
            }
        )
    )
    monkeypatch.setattr(settings, "google_play_package_name", "com.porw.worker")
    monkeypatch.setattr(settings, "google_service_account_json_path", str(key_file))
    monkeypatch.setattr(settings, "play_integrity_min_verdict", "MEETS_STRONG_INTEGRITY")


def _mock_token_and_decode(
    monkeypatch: pytest.MonkeyPatch, decode_response: dict, decode_status: int = 200
):
    def fake_post(url, **kwargs):
        req = httpx.Request("POST", url)
        if url == "https://oauth2.googleapis.com/token":
            return httpx.Response(200, json={"access_token": "fake-token"}, request=req)
        return httpx.Response(decode_status, json=decode_response, request=req)

    monkeypatch.setattr(httpx, "post", fake_post)


def test_meets_bar_logic() -> None:
    assert _verdict_meets_bar(["MEETS_STRONG_INTEGRITY"], "MEETS_STRONG_INTEGRITY")
    assert _verdict_meets_bar(["MEETS_DEVICE_INTEGRITY"], "MEETS_BASIC_INTEGRITY")
    assert not _verdict_meets_bar(["MEETS_BASIC_INTEGRITY"], "MEETS_STRONG_INTEGRITY")
    assert not _verdict_meets_bar([], "MEETS_BASIC_INTEGRITY")


def test_strong_integrity_valid_token_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_token_and_decode(
        monkeypatch,
        {
            "tokenPayloadExternal": {
                "requestDetails": {"nonce": "the-nonce"},
                "appIntegrity": {"appRecognitionVerdict": "PLAY_RECOGNIZED"},
                "deviceIntegrity": {"deviceRecognitionVerdict": ["MEETS_STRONG_INTEGRITY"]},
            }
        },
    )
    result = PlayIntegrityVerifier().verify(None, None, "token", "the-nonce")
    assert result["valid"] is True


def test_wrong_nonce_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_token_and_decode(
        monkeypatch,
        {
            "tokenPayloadExternal": {
                "requestDetails": {"nonce": "different-nonce"},
                "appIntegrity": {"appRecognitionVerdict": "PLAY_RECOGNIZED"},
                "deviceIntegrity": {"deviceRecognitionVerdict": ["MEETS_STRONG_INTEGRITY"]},
            }
        },
    )
    result = PlayIntegrityVerifier().verify(None, None, "token", "the-nonce")
    assert result["valid"] is False
    assert result["nonce_ok"] is False


def test_weak_device_verdict_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_token_and_decode(
        monkeypatch,
        {
            "tokenPayloadExternal": {
                "requestDetails": {"nonce": "the-nonce"},
                "appIntegrity": {"appRecognitionVerdict": "PLAY_RECOGNIZED"},
                "deviceIntegrity": {"deviceRecognitionVerdict": ["MEETS_BASIC_INTEGRITY"]},
            }
        },
    )
    result = PlayIntegrityVerifier().verify(None, None, "token", "the-nonce")
    assert result["valid"] is False
    assert result["device_meets_bar"] is False


def test_unrecognized_app_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_token_and_decode(
        monkeypatch,
        {
            "tokenPayloadExternal": {
                "requestDetails": {"nonce": "the-nonce"},
                "appIntegrity": {"appRecognitionVerdict": "UNRECOGNIZED_VERSION"},
                "deviceIntegrity": {"deviceRecognitionVerdict": ["MEETS_STRONG_INTEGRITY"]},
            }
        },
    )
    result = PlayIntegrityVerifier().verify(None, None, "token", "the-nonce")
    assert result["valid"] is False
    assert result["app_recognized"] is False


def test_api_error_status_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_token_and_decode(monkeypatch, {"error": "invalid token"}, decode_status=400)
    result = PlayIntegrityVerifier().verify(None, None, "token", "the-nonce")
    assert result["valid"] is False


def test_missing_package_name_raises_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "google_play_package_name", None)
    with pytest.raises(PlayIntegrityConfigError):
        PlayIntegrityVerifier().verify(None, None, "token", "the-nonce")
