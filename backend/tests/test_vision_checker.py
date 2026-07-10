"""D5 vision-check response parsing (Anthropic path) — HTTP is mocked; this
proves OUR prompt/parsing/error-handling logic is correct, not that a live
Anthropic call succeeds (needs a real ANTHROPIC_API_KEY, see ai_checks.py)."""

import httpx
import pytest

from app.core.config import settings
from app.modules.verification.ai_checks import (
    AnthropicVisionChecker,
    DevStubVisionChecker,
    VisionCheckConfigError,
    get_vision_checker,
)


@pytest.fixture(autouse=True)
def _configure(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")


def _mock_response(monkeypatch: pytest.MonkeyPatch, content_text: str, status: int = 200):
    def fake_post(url, **kwargs):
        body = {"content": [{"type": "text", "text": content_text}]}
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)


def test_dev_stub_always_passes() -> None:
    result = DevStubVisionChecker().check(b"", "jpg", "task", "brief")
    assert result["looks_genuine"] is True
    assert result["matches_task"] is True


def test_get_vision_checker_selects_by_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "vision_check_provider", "dev-stub")
    assert isinstance(get_vision_checker(), DevStubVisionChecker)
    monkeypatch.setattr(settings, "vision_check_provider", "anthropic")
    assert isinstance(get_vision_checker(), AnthropicVisionChecker)


def test_anthropic_parses_valid_json_response(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = (
        '{"looks_genuine": true, "matches_task": true, '
        '"confidence": 0.92, "reasoning": "clean shelf photo"}'
    )
    _mock_response(monkeypatch, payload)
    result = AnthropicVisionChecker().check(b"fake-bytes", "jpg", "Photograph the shelf", "")
    assert result["looks_genuine"] is True
    assert result["matches_task"] is True
    assert result["confidence"] == 0.92


def test_anthropic_parses_code_fenced_json(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = (
        '```json\n{"looks_genuine": false, "matches_task": false, '
        '"confidence": 0.4, "reasoning": "looks synthetic"}\n```'
    )
    _mock_response(monkeypatch, payload)
    result = AnthropicVisionChecker().check(b"fake-bytes", "jpg", "task", "")
    assert result["looks_genuine"] is False


def test_anthropic_flags_on_unparseable_response(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_response(monkeypatch, "I cannot help with that request.")
    result = AnthropicVisionChecker().check(b"x", "jpg", "task", "")
    assert result["looks_genuine"] is False
    assert result["matches_task"] is False
    assert "unparseable" in result["reasoning"]


def test_anthropic_flags_on_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_response(monkeypatch, "", status=401)
    result = AnthropicVisionChecker().check(b"x", "jpg", "task", "")
    assert result["looks_genuine"] is False


def test_missing_api_key_raises_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    with pytest.raises(VisionCheckConfigError):
        AnthropicVisionChecker().check(b"x", "jpg", "task", "")
