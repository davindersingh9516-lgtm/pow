import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.users.models import DevicePlatform

SHA256_HEX = r"^[0-9a-f]{64}$"


class SessionCreate(BaseModel):
    device_fingerprint: str = Field(pattern=SHA256_HEX)
    device_platform: DevicePlatform
    # base64 raw Ed25519 public key (32 bytes) — pinned to the fingerprint on first use.
    device_pubkey: str = Field(min_length=40, max_length=64)


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    challenge_nonce: str
    expires_at: datetime
