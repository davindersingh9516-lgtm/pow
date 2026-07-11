"""Media storage abstraction. D5's genAI-detection and vision-LLM task-match
checks need the real image bytes — previously only a client-supplied
`storage_key` string existed with nothing behind it (`sha256`/`phash` were sent,
but no actual upload path existed, so there was no image to inspect).

LocalDiskStorage is the dev/CI backend (writes under `uploads/`, gitignored).
The same Protocol lets a presigned-S3 backend slot in later without touching
callers — see docs/payout-rails.md-style "swap the provider, not the app."
"""

import hashlib
from pathlib import Path
from typing import Protocol

from app.core.config import settings


class StorageBackend(Protocol):
    def save(self, key: str, data: bytes) -> None: ...
    def read(self, key: str) -> bytes: ...
    def exists(self, key: str) -> bool: ...


class LocalDiskStorage:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        # Keys are server-generated (sha256-derived) — safe to join directly, but a
        # malformed/attacker-supplied key must never escape `root`. `Path(root) / key`
        # silently discards `root` if `key` looks like a Windows drive path ("C:/x")
        # or a POSIX-absolute path — so reject those outright, then resolve and verify
        # containment rather than trust string-level ".." stripping.
        if ":" in key or key.startswith(("/", "\\")):
            raise ValueError(f"invalid storage key: {key!r}")
        candidate = (self.root / key).resolve()
        root_resolved = self.root.resolve()
        if not candidate.is_relative_to(root_resolved):
            raise ValueError(f"storage key escapes storage root: {key!r}")
        return candidate

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).exists()


_storage: StorageBackend | None = None


def get_storage() -> StorageBackend:
    global _storage
    if _storage is None:
        _storage = LocalDiskStorage(Path(settings.media_storage_root))
    return _storage


def storage_key_for(sha256_hex: str, kind: str) -> str:
    ext = {"photo": "jpg", "video": "mp4"}.get(kind, "bin")
    # Content-addressed: same bytes always land at the same key (natural dedup).
    return f"media/{sha256_hex[:2]}/{sha256_hex}.{ext}"


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
