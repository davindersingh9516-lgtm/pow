import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.types import str_enum


class DisputeStatus(enum.StrEnum):
    OPEN = "open"
    RESOLVED_UPHELD = "resolved_upheld"  # proof stands, fee forfeited
    RESOLVED_REFUNDED = "resolved_refunded"  # payout reversed, fee returned


class Dispute(Base):
    __tablename__ = "disputes"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id"), index=True)
    proof_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("proofs.id"))
    opened_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(Text)
    # Deters frivolous disputes (blueprint §6): forfeited on uphold, returned on refund.
    fee_cents: Mapped[int] = mapped_column(Integer)
    status: Mapped[DisputeStatus] = mapped_column(
        str_enum(DisputeStatus), default=DisputeStatus.OPEN, index=True
    )
    resolution_note: Mapped[str | None] = mapped_column(Text)
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
