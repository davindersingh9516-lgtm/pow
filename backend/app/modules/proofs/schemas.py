import uuid
from datetime import datetime

from geoalchemy2.shape import to_shape
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.modules.proofs.models import MediaKind, Proof, ProofMedia, ProofStatus
from app.modules.users.models import DevicePlatform

SHA256_HEX = r"^[0-9a-f]{64}$"


class MediaIn(BaseModel):
    kind: MediaKind
    # Opaque reference until the media-upload service (presigned S3) ships.
    storage_key: str = Field(min_length=1, max_length=512)
    sha256: str = Field(pattern=SHA256_HEX)
    phash: str = Field(min_length=8, max_length=64)
    captured_at: AwareDatetime | None = None


class ProofSubmit(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    captured_at: AwareDatetime
    challenge_nonce: str = Field(min_length=8, max_length=64)
    # hash(media + GPS + time + challenge), signed on-device (threat-model D3).
    # Signature verification against device keys lands with the attestation module.
    payload_hash: str = Field(pattern=SHA256_HEX)
    payload_signature: str = Field(min_length=16)
    device_fingerprint: str = Field(pattern=SHA256_HEX)
    device_platform: DevicePlatform
    attestation_verdict: dict = Field(default_factory=dict)
    media: list[MediaIn] = Field(min_length=1, max_length=10)


class MediaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
