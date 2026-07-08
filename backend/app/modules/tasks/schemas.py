import uuid
from datetime import datetime

from geoalchemy2.shape import to_shape
from pydantic import BaseModel, Field

from app.modules.tasks.models import (
    EscrowStatus,
    Task,
    TaskCategory,
    TaskStatus,
    VerificationTier,
)


class TaskCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    category: TaskCategory
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_m: int = Field(default=100, ge=10, le=10_000)
    price_cents: int = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    tier: VerificationTier = VerificationTier.SINGLE_VALIDATOR
    instructions: dict = Field(default_factory=dict)


class TaskOut(BaseModel):
    id: uuid.UUID
    poster_id: uuid.UUID
    category: TaskCategory
    title: str
    status: TaskStatus
    escrow_status: EscrowStatus
    tier: VerificationTier
    price_cents: int
    currency: str
    lat: float
    lng: float
    radius_m: int
    claimed_by: uuid.UUID | None
    claim_expires_at: datetime | None
    expires_at: datetime | None
    created_at: datetime

    @classmethod
    def from_task(cls, t: Task) -> "TaskOut":
        point = to_shape(t.location)
        return cls(
            id=t.id,
            poster_id=t.poster_id,
            category=t.category,
            title=t.title,
            status=t.status,
            escrow_status=t.escrow_status,
            tier=t.tier,
            price_cents=t.price_cents,
            currency=t.currency,
            lat=point.y,
            lng=point.x,
            radius_m=t.radius_m,
            claimed_by=t.claimed_by,
            claim_expires_at=t.claim_expires_at,
            expires_at=t.expires_at,
            created_at=t.created_at,
        )
