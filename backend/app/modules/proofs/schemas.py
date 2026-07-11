import uuid
from datetime import datetime

from geoalchemy2.shape import to_shape
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.modules.proofs.models import MediaKind, Proof, ProofMedia, ProofStatus

SHA256_HEX = r"^[0-9a-f]{64}$"


class MediaUploadIn(BaseModel):
    kind: MediaKind
    data_b64: str = Field(min_length=1)


class MediaUploadOut(BaseModel):
    storage_key: str
    sha256: str


class MediaIn(BaseModel):
    kind: MediaKind
    # Opaque reference until the media-upload service (presigned S3) ships.
    storage_key: str = Field(min_length=1, max_length=512)
    sha256: str = Field(pattern=SHA256_HEX)
    phash: str = Field(min_length=8, max_length=64)
    # No client-supplied captured_at (threat-model D1): a per-media timestamp here
    # would be unsigned, unbound attack surface. Every media row's timestamp is
    # derived from the top-level, hash-and-signature-bound ProofSubmit.captured_at.


class ProofSubmit(BaseModel):
    # Issued by POST /v1/tasks/{id}/capture-session; single-use, carries the nonce.
    capture_session_id: uuid.UUID
    # Opaque device-integrity token bound to the session nonce (Play Integrity /
    # App Attest in production, dev-stub in development) — verified server-side (D2).
    attestation_token: str = Field(min_length=2, max_length=8192)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    captured_at: AwareDatetime
    # sha256 over the canonical payload (docs/proof-spec.md) — recomputed server-side.
    payload_hash: str = Field(pattern=SHA256_HEX)
    # base64 Ed25519 signature over payload_hash by the session device key (D3).
    payload_signature: str = Field(min_length=16, max_length=512)
    media: list[MediaIn] = Field(min_length=1, max_length=10)


class MediaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: MediaKind
    storage_key: str
    sha256: str
    phash: str


class ProofOut(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    worker_id: uuid.UUID
    status: ProofStatus
    lat: float
    lng: float
    captured_at: datetime
    ai_checks: dict
    media: list[MediaOut]
    created_at: datetime

    @classmethod
    def from_proof(cls, proof: Proof, media: list[ProofMedia]) -> "ProofOut":
        point = to_shape(proof.captured_gps)
        return cls(
            id=proof.id,
            task_id=proof.task_id,
            worker_id=proof.worker_id,
            status=proof.status,
            lat=point.y,
            lng=point.x,
            captured_at=proof.captured_at,
            ai_checks=proof.ai_checks,
            media=[MediaOut.model_validate(m) for m in media],
            created_at=proof.created_at,
        )
