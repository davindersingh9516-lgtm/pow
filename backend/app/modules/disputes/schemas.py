import enum
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.disputes.models import DisputeStatus


class DisputeOpen(BaseModel):
    reason: str = Field(min_length=10, max_length=2000)


class DisputeOutcome(enum.StrEnum):
    UPHOLD_PROOF = "uphold_proof"
    REFUND_POSTER = "refund_poster"


class DisputeResolve(BaseModel):
    outcome: DisputeOutcome
    note: str = Field(default="", max_length=2000)


class DisputeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    proof_id: uuid.UUID
    status: DisputeStatus
    reason: str
    fee_cents: int
    resolution_note: str | None
    created_at: datetime
    resolved_at: datetime | None
