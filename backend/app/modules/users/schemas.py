import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.users.models import KycStatus, UserRole, UserStatus


class UserCreate(BaseModel):
    role: UserRole
    display_name: str | None = None
    phone: str | None = None
    email: str | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: UserRole
    status: UserStatus
    kyc_status: KycStatus
    display_name: str | None
    created_at: datetime
