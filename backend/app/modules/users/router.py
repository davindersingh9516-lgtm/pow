import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.config import settings
from app.core.db import get_db
from app.core.errors import ForbiddenError, NotFoundError
from app.modules.users import service
from app.modules.users.models import KycStatus, User, UserRole
from app.modules.users.schemas import UserCreate, UserOut
from app.modules.users.service import bind_device, require_role

router = APIRouter(tags=["users"])


class KycSubmit(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    id_document_type: str = Field(min_length=2, max_length=50)
    id_document_reference: str = Field(min_length=2, max_length=100)


class KycOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    full_name: str
    id_document_type: str
    id_document_reference: str
    status: KycStatus
    review_note: str | None
    submitted_at: datetime


class KycDecision(BaseModel):
    approve: bool
    note: str = Field(default="", max_length=1000)


@router.post("/v1/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, db: Session = Depends(get_db)) -> User:
    # Self-registering as admin would let anyone bypass every admin-gated endpoint —
    # the same dev-only convention already used for the dev faucet and dev-stub
    # attestation (real admin accounts are provisioned out-of-band in production).
    if body.role == UserRole.ADMIN and settings.app_env != "dev":
        raise ForbiddenError("admin accounts cannot self-register outside dev")
    user = User(
        role=body.role,
        display_name=body.display_name,
        phone=body.phone,
        email=body.email,
    )
    db.add(user)
    db.flush()
    # Device fingerprint binding at signup (threat-model D2/T6, sybil layer 1) —
    # optional because posters/admins have no device identity to bind.
    if body.device is not None:
        bind_device(db, user.id, body.device.fingerprint, body.device.platform, body.device.pubkey)
    db.commit()
    return user


@router.get("/v1/users/me", response_model=UserOut)
def me(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("user not found")
    return user


@router.post("/v1/users/kyc", response_model=KycOut, status_code=201)
def submit_kyc(
    body: KycSubmit,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> KycOut:
    record = service.submit_kyc(
        db, user_id, body.full_name, body.id_document_type, body.id_document_reference
    )
    db.commit()
    return KycOut.model_validate(record)


@router.get("/v1/review/kyc", response_model=list[KycOut])
def pending_kyc(
    limit: int = Query(default=50, ge=1, le=100),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[KycOut]:
    require_role(db, user_id, UserRole.ADMIN)
    return [KycOut.model_validate(r) for r in service.list_pending_kyc(db, limit)]


@router.post("/v1/review/kyc/{target_user_id}/decision", response_model=KycOut)
def decide_kyc(
    target_user_id: uuid.UUID,
    body: KycDecision,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> KycOut:
    admin = require_role(db, user_id, UserRole.ADMIN)
    record = service.review_kyc(db, target_user_id, admin.id, body.approve, body.note)
    db.commit()
    return KycOut.model_validate(record)
