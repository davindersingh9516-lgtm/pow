import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.safety.models import (
    KybRecord,
    KybStatus,
    ReportCategory,
    ReportStatus,
    SafetyReport,
)
from app.modules.tasks.models import Task
from app.modules.users.models import UserRole
from app.modules.users.service import get_user, require_role

# Tasks above this price require a VERIFIED poster (KYB-lite gate, blueprint §6).
KYB_REQUIRED_ABOVE_CENTS = 2000


def kyb_status(db: Session, user_id: uuid.UUID) -> KybStatus | None:
    return db.execute(
        select(KybRecord.status).where(KybRecord.user_id == user_id)
    ).scalar_one_or_none()


def submit_kyb(
    db: Session,
    user_id: uuid.UUID,
    org_name: str,
    website: str | None,
    contact_email: str,
) -> KybRecord:
    require_role(db, user_id, UserRole.POSTER)
    record = db.execute(
        select(KybRecord).where(KybRecord.user_id == user_id)
    ).scalar_one_or_none()
    if record is None:
        record = KybRecord(
            user_id=user_id, org_name=org_name, website=website, contact_email=contact_email
        )
        db.add(record)
    else:
        # Resubmission resets to pending — a rejected poster can try again with
        # better information, but never self-upgrades to verified.
        record.org_name = org_name
        record.website = website
        record.contact_email = contact_email
        record.status = KybStatus.PENDING
        record.review_note = None
    db.flush()
    return record


def review_kyb(
    db: Session, user_id: uuid.UUID, admin_id: uuid.UUID, approve: bool, note: str
) -> KybRecord:
    record = db.execute(
        select(KybRecord).where(KybRecord.user_id == user_id)
    ).scalar_one_or_none()
    if record is None:
        raise NotFoundError("no KYB submission for this user")
    record.status = KybStatus.VERIFIED if approve else KybStatus.REJECTED
    record.review_note = note
    record.reviewed_by = admin_id
    record.reviewed_at = datetime.now(UTC)
    db.flush()
    return record


def list_pending_kyb(db: Session, limit: int = 50) -> list[KybRecord]:
    return list(
        db.execute(
            select(KybRecord)
            .where(KybRecord.status == KybStatus.PENDING)
            .order_by(KybRecord.submitted_at)
            .limit(limit)
        ).scalars()
    )


def report_task(
    db: Session,
    task_id: uuid.UUID,
    reporter_id: uuid.UUID,
    category: ReportCategory,
    details: str,
) -> SafetyReport:
    get_user(db, reporter_id)
    if db.get(Task, task_id) is None:
        raise NotFoundError("task not found")
    report = SafetyReport(
        task_id=task_id, reporter_id=reporter_id, category=category, details=details
    )
    db.add(report)
    db.flush()
    return report


def list_open_reports(db: Session, limit: int = 50) -> list[SafetyReport]:
    return list(
        db.execute(
            select(SafetyReport)
            .where(SafetyReport.status == ReportStatus.OPEN)
            .order_by(SafetyReport.created_at)
            .limit(limit)
        ).scalars()
    )
