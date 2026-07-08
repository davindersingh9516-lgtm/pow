"""C2PA-style payload chain (threat-model D3). Format spec: docs/proof-spec.md —
the mobile capture flow MUST produce byte-identical canonical payloads."""

import base64
import hashlib
from datetime import UTC, datetime

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def canonical_payload(
    challenge_nonce: str,
    captured_at: datetime,
    lat: float,
    lng: float,
    media_sha256s: list[str],
) -> str:
    return "|".join(
        [
            challenge_nonce,
            captured_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            f"{lat:.6f}",
            f"{lng:.6f}",
            *sorted(media_sha256s),
        ]
    )


def compute_payload_hash(
    challenge_nonce: str,
    captured_at: datetime,
    lat: float,
    lng: float,
    media_sha256s: list[str],
) -> str:
    return hashlib.sha256(
        canonical_payload(challenge_nonce, captured_at, lat, lng, media_sha256s).encode("ascii")
    ).hexdigest()


def verify_signature(pubkey_b64: str, payload_hash: str, signature_b64: str) -> bool:
    """Ed25519 signature over the ASCII payload-hash hex, by the session device key."""
    try:
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(pubkey_b64))
        key.verify(base64.b64decode(signature_b64), payload_hash.encode("ascii"))
    except (InvalidSignature, ValueError):
        return False
    return True
