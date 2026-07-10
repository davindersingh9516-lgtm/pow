import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.users.models import DevicePlatform, KycStatus, UserRole, UserStatus

SHA256_HEX = r"^[0-9a-f]{64}$"


class DeviceInfo(BaseModel):
    """Optional signup-time device binding (threat-model D2/T6 — sybil layer 1).
    The mobile app already generates its device identity before calling
    createWorker, so it can bind fingerprint<->key at account creation instead of
    waiting for the first capture session."""

    fingerprint: str = Field(pattern=SHA256_HEX)
    platform: DevicePlatform
    pubkey: str = Field(min_length=40, max_length=64)


class UserCreate(BaseModel):
    role: UserRole
    display_name: str | None = None
    phone: str | None = None
    email: str | None = None
    device: DeviceInfo | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: UserRole
    status: UserStatus
    kyc_status: KycStatus
    display_name: str | None
    created_at: datetime
