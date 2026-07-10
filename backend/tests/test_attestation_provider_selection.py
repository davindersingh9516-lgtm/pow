"""Platform-aware provider selection (threat-model D2) — Play Integrity is
Android-only, App Attest is iOS-only, and dev-stub must never run outside dev."""

import pytest

from app.core.config import settings
from app.modules.attestation.verifier import DevStubVerifier, get_verifier
from app.modules.users.models import DevicePlatform


def test_dev_stub_selected_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "attestation_provider", "dev-stub")
    monkeypatch.setattr(settings, "app_env", "dev")
    verifier = get_verifier(DevicePlatform.ANDROID)
    assert isinstance(verifier, DevStubVerifier)


def test_dev_stub_blocked_outside_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "attestation_provider", "dev-stub")
    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(RuntimeError, match="dev-stub"):
        get_verifier(DevicePlatform.ANDROID)


def test_live_selects_play_integrity_for_android(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "attestation_provider", "live")
    verifier = get_verifier(DevicePlatform.ANDROID)
    assert verifier.provider == "play-integrity"


def test_live_selects_app_attest_for_ios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "attestation_provider", "live")
    verifier = get_verifier(DevicePlatform.IOS)
    assert verifier.provider == "app-attest"
