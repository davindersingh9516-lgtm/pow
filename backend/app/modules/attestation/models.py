import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.types import str_enum


class SessionStatus(enum.StrEnum):
    ISSUED = "issued"
    USED = "used"
    EXPIRED = "expired"
    SUPERSEDED = "superseded"


class CaptureSession(Base):
    """Server-issued capture window carrying the challenge nonce (threat-model D4)
    an attested submission must bind. Single-use: replaying a whole session is
    structurally impossible, and a failed attestation burns the nonce."""

    __tablename__ = "capture_sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id"), index=True)
    worker_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id"))
    challenge_nonce: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[SessionStatus] = mapped_column(
        str_enum(SessionStatus), default=SessionStatus.ISSUED, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
