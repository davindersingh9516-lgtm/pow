import enum
import uuid
from datetime import datetime

from geoalchemy2 import Geography
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.types import str_enum


class TaskCategory(enum.StrEnum):
    # Category WHITELIST (blueprint §6, safety module) — anything outside this enum is
    # rejected at the API edge; banned categories never get an enum value.
    RETAIL_AUDIT = "retail_audit"
    ADDRESS_VERIFY = "address_verify"
    ASSET_VERIFY = "asset_verify"
    APP_TESTING = "app_testing"
    MAPPING = "mapping"


class VerificationTier(enum.StrEnum):
    # Pricing/margin per tier lives in docs/unit-economics.md — keep in sync.
    AI_ONLY = "ai_only"
    SINGLE_VALIDATOR = "single_validator"
    CONSENSUS_2OF3 = "consensus_2of3"


class TaskStatus(enum.StrEnum):
    DRAFT = "draft"
    OPEN = "open"
    CLAIMED = "claimed"
    SUBMITTED = "submitted"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    PAID = "paid"
    REJECTED = "rejected"
    DISPUTED = "disputed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class EscrowStatus(enum.StrEnum):
    # Funds escrow BEFORE a task goes OPEN (docs/payout-rails.md §2).
    UNFUNDED = "unfunded"
    HELD = "held"
    RELEASED = "released"
    REFUNDED = "refunded"


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (CheckConstraint("price_cents > 0", name="ck_tasks_price_positive"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    poster_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    category: Mapped[TaskCategory] = mapped_column(str_enum(TaskCategory))
    title: Mapped[str] = mapped_column(String(200))
    # Structured brief: capture steps, reference images, challenge config (threat-model D4).
    instructions: Mapped[dict] = mapped_column(JSONB, default=dict)

    location = mapped_column(Geography(geometry_type="POINT", srid=4326), nullable=False)
    radius_m: Mapped[int] = mapped_column(Integer, default=100)

    price_cents: Mapped[int]
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    tier: Mapped[VerificationTier] = mapped_column(
        str_enum(VerificationTier), default=VerificationTier.SINGLE_VALIDATOR
    )

    status: Mapped[TaskStatus] = mapped_column(
        str_enum(TaskStatus), default=TaskStatus.DRAFT, index=True
    )
    escrow_status: Mapped[EscrowStatus] = mapped_column(
        str_enum(EscrowStatus), default=EscrowStatus.UNFUNDED
    )

    # Single-claim lock + timeout (blueprint §6): one worker at a time; expired claims relist.
    claimed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claim_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set on payout; anchors the 72h poster dispute window (blueprint §6).
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
