import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.types import str_enum


class UserRole(enum.StrEnum):
    WORKER = "worker"
    POSTER = "poster"
    ADMIN = "admin"


class UserStatus(enum.StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    BANNED = "banned"


class KycStatus(enum.StrEnum):
    # KYC happens at first WITHDRAWAL, not signup (threat-model D8).
    NONE = "none"
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class DevicePlatform(enum.StrEnum):
    ANDROID = "android"
    IOS = "ios"


class AttestationStatus(enum.StrEnum):
    UNVERIFIED = "unverified"
    PASSED = "passed"
    FAILED = "failed"
    BLOCKED = "blocked"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    role: Mapped[UserRole] = mapped_column(str_enum(UserRole))
    status: Mapped[UserStatus] = mapped_column(str_enum(UserStatus), default=UserStatus.ACTIVE)
    kyc_status: Mapped[KycStatus] = mapped_column(str_enum(KycStatus), default=KycStatus.NONE)
    phone: Mapped[str | None] = mapped_column(String(20), unique=True)
    email: Mapped[str | None] = mapped_column(String(255), unique=True)
    display_name: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Device(Base):
    """One row per (user, physical device) — device-fingerprint binding at signup is
    sybil layer 1 (threat-model D2/T6)."""

    __tablename__ = "devices"
    __table_args__ = (UniqueConstraint("user_id", "fingerprint_sha256"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    platform: Mapped[DevicePlatform] = mapped_column(str_enum(DevicePlatform))
    fingerprint_sha256: Mapped[str] = mapped_column(String(64), index=True)
    # base64 raw Ed25519 public key; capture payloads must verify against it (D3).
    pubkey: Mapped[str | None] = mapped_column(Text)
    attestation_status: Mapped[AttestationStatus] = mapped_column(
        str_enum(AttestationStatus), default=AttestationStatus.UNVERIFIED
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
