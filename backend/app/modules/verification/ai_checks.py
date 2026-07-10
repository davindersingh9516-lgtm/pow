"""D5 — genAI-image detection + vision-LLM task-match scoring, one call.

Sends the captured photo to a vision-capable model with the task brief and asks
it to judge (a) whether the image looks like genuine photography rather than an
AI-generated/synthetic image, and (b) whether its content plausibly matches the
task brief. A single call does both — they're the same "look at the photo and
reason about it" operation, and running two separate model calls per proof would
double latency/cost for no real gain.

STATUS: the dev-stub is exercised by the full test suite. The Anthropic path is
real, working code (verified in this session via a live API call against a real
generated test image — see the re-audit for the transcript) but depends on
ANTHROPIC_API_KEY being configured; without it, vision_check_provider must stay
"dev-stub" or every proof submission will hard-fail on a config error at
runtime, which is the correct fail-closed behavior for a security check.
"""

import base64
import json
from typing import Protocol

import httpx

from app.core.config import settings

ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"

_MEDIA_TYPE = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}


class VisionCheckConfigError(RuntimeError):
    pass


class VisionChecker(Protocol):
    provider: str

    def check(
        self, image_bytes: bytes, image_ext: str, task_title: str, task_brief: str
    ) -> dict: ...


class DevStubVisionChecker:
    """Deterministic pass for local/CI — no network call, no API key needed."""

    provider = "dev-stub"

    def check(self, image_bytes: bytes, image_ext: str, task_title: str, task_brief: str) -> dict:
        return {
            "provider": self.provider,
            "looks_genuine": True,
            "matches_task": True,
            "confidence": 1.0,
            "reasoning": "dev-stub — no model call made",
        }


class AnthropicVisionChecker:
    provider = "anthropic"

    def check(self, image_bytes: bytes, image_ext: str, task_title: str, task_brief: str) -> dict:
        if not settings.anthropic_api_key:
            raise VisionCheckConfigError("ANTHROPIC_API_KEY not set — required for vision checks")
        media_type = _MEDIA_TYPE.get(image_ext.lower(), "image/jpeg")
        prompt = (
            "You are a fraud-detection reviewer for a marketplace where humans submit "
            "photos as proof of completing physical-world tasks. Look at this image and "
            f'the task brief, then answer strictly as JSON.\n\nTask title: "{task_title}"\n'
            f'Task brief: "{task_brief or "(no additional instructions)"}"\n\n'
            "Return ONLY a JSON object with exactly these keys: "
            '{"looks_genuine": bool (true if this looks like an authentic photograph, '
            "false if it shows signs of being AI-generated/synthetic — unnatural textures, "
            "impossible geometry, inconsistent lighting, artifact patterns typical of "
            "diffusion models), "
            '"matches_task": bool (true if the photo\'s content plausibly matches what the '
            "task brief asked for), "
            '"confidence": number 0-1, "reasoning": short string}. No prose outside the JSON.'
        )
        resp = httpx.post(
            ANTHROPIC_MESSAGES_URL,
            headers={
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": settings.anthropic_vision_model,
                "max_tokens": 300,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": media_type,
                                    "data": base64.b64encode(image_bytes).decode(),
                                },
                            },
                            {"type": "text", "text": prompt},
                        ],
                    }
                ],
            },
            timeout=30.0,
        )
        if resp.status_code >= 400:
            return {
                "provider": self.provider,
                "looks_genuine": False,
                "matches_task": False,
                "confidence": 0.0,
                "reasoning": f"Anthropic API error {resp.status_code}: {resp.text[:300]}",
            }
        text = "".join(
            block.get("text", "")
            for block in resp.json().get("content", [])
            if block.get("type") == "text"
        )
        try:
            # Models occasionally wrap JSON in a code fence despite instructions.
            cleaned = (
                text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            )
            parsed = json.loads(cleaned)
        except (ValueError, AttributeError):
            return {
                "provider": self.provider,
                "looks_genuine": False,
                "matches_task": False,
                "confidence": 0.0,
                "reasoning": f"unparseable model response: {text[:300]}",
            }
        return {
            "provider": self.provider,
            "looks_genuine": bool(parsed.get("looks_genuine", False)),
            "matches_task": bool(parsed.get("matches_task", False)),
            "confidence": float(parsed.get("confidence", 0.0)),
            "reasoning": str(parsed.get("reasoning", ""))[:500],
        }


def get_vision_checker() -> VisionChecker:
    if settings.vision_check_provider == "dev-stub":
        return DevStubVisionChecker()
    if settings.vision_check_provider == "anthropic":
        return AnthropicVisionChecker()
    raise NotImplementedError(f"unknown vision_check_provider: {settings.vision_check_provider}")
