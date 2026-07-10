import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.db import get_db
from app.modules.safety import service
from app.modules.safety.models import KybStatus, ReportCategory, ReportStatus
from app.modules.users.models import UserRole
from app.modules.users.service import require_role

router = APIRouter(tags=["safety"])


class KybSubmit(BaseModel):
    org_name: str = Field(min_length=2, max_length=200)
    website: str | None = Field(default=None, max_length=255)
    contact_email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)


class KybOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    org_name: str
    status: KybStatus
    review_note: str | None
    submitted_at: datetime


class KybDecision(BaseModel):
    approve: bool
    note: str = Field(default="", max_length=1000)


class ReportIn(BaseModel):
    category: ReportCategory
    details: str = Field(min_length=5, max_length=2000)


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    category: ReportCategory
    details: str
    status: ReportStatus
    created_at: datetime


@router.post("/v1/safety/kyb", response_model=KybOut, status_code=201)
def submit_kyb(
    body: KybSubmit,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> KybOut:
    record = service.submit_kyb(db, user_id, body.org_name, body.website, body.contact_email)
    db.commit()
    return KybOut.model_validate(record)


@router.post("/v1/tasks/{task_id}/report", response_model=ReportOut, status_code=201)
def report_task(
    task_id: uuid.UUID,
    body: ReportIn,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ReportOut:
    report = service.report_task(db, task_id, user_id, body.category, body.details)
    db.commit()
    return ReportOut.model_validate(report)


@router.get("/v1/review/kyb", response_model=list[KybOut])
def pending_kyb(
    limit: int = Query(default=50, ge=1, le=100),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[KybOut]:
    require_role(db, user_id, UserRole.ADMIN)
    return [KybOut.model_validate(r) for r in service.list_pending_kyb(db, limit)]


@router.post("/v1/review/kyb/{poster_id}/decision", response_model=KybOut)
def decide_kyb(
    poster_id: uuid.UUID,
    body: KybDecision,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> KybOut:
    admin = require_role(db, user_id, UserRole.ADMIN)
    record = service.review_kyb(db, poster_id, admin.id, body.approve, body.note)
    db.commit()
    return KybOut.model_validate(record)


@router.get("/v1/review/safety-reports", response_model=list[ReportOut])
def open_reports(
    limit: int = Query(default=50, ge=1, le=100),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[ReportOut]:
    require_role(db, user_id, UserRole.ADMIN)
    return [ReportOut.model_validate(r) for r in service.list_open_reports(db, limit)]
