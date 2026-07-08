import enum
import uuid
from datetime import datetime

from geoalchemy2 import Geography
from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.types import str_enum


class ProofStatus(enum.StrEnum):
    SUBMITTED = "submitted"
    AI_CHECKED = "ai_checked"
    IN_VALIDATION = "in_validation"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    # One retry only (blueprint §6 — partial-proof resubmission).
    RESUBMIT_REQUESTED = "resubmit_requested"


class MediaKind(enum.StrEnum):
    PHOTO = "photo"
    VIDEO = "video"


class Proof(Base):
    """One attested capture session submitted against a task (threat-model D1–D5)."""

    __tablename__ = "proofs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id"), index=True)
    worker_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id"))

    status: Mapped[ProofStatus] = mapped_column(
        str_enum(ProofStatus), default=ProofStatus.SUBMITTED, index=True
    )

    captured_gps = mapped_column(Geography(geometry_type="POINT", srid=4326), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Per-task nonce the capture must incorporate (D4) — makes pre-generated media useless.
    challenge_nonce: Mapped[str] = mapped_column(String(64))
    # hash(media + GPS + time + challenge) signed on-device inside the attested session (D3).
    # UNIQUE = exact-replay rejection at the DB layer (T4).
    payload_hash: Mapped[str] = mapped_column(String(64), unique=True)
    payload_signature: Mapped[str] = mapped_column(Text)

    attestation_verdict: Mapped[dict] = mapped_column(JSONB, default=dict)  # D2 raw verdicts
    ai_checks: Mapped[dict] = mapped_column(JSONB, default=dict)  # D5 scores

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ProofMedia(Base):
    __tablename__ = "proof_media"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    proof_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("proofs.id"), index=True)
    kind: Mapped[MediaKind] = mapped_column(str_enum(MediaKind))
    storage_key: Mapped[str] = mapped_column(String(512))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    # Perceptual hash, indexed for cross-history near-duplicate detection (D5/T4).
    # Deliberately NOT unique — resubmission flows may legitimately reuse media;
    # fuzzy dedup verdicts belong to the verification pipeline, not the schema.
    phash: Mapped[str] = mapped_column(String(64), index=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
