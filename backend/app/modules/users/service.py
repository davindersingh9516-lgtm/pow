import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError
from app.modules.users.models import (
    Device,
    DevicePlatform,
    KycRecord,
    KycStatus,
    User,
    UserRole,
)


def get_user(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("user not found")
    return user


def require_role(db: Session, user_id: uuid.UUID, role: UserRole) -> User:
    user = get_user(db, user_id)
    if user.role != role:
        raise ForbiddenError(f"requires role {role}")
    return user


def bind_device(
    db: Session,
    user_id: uuid.UUID,
    fingerprint: str,
    platform: DevicePlatform,
    pubkey: str,
) -> Device:
    """Device-fingerprint binding + Ed25519 key pinning (threat-model D2/T6). Called
    at signup (mobile app already has its device identity before creating the
    account) and again on every capture-session open, so a worker who signs up on
    one device and later adds another is still bound correctly on each."""
    device = db.execute(
        select(Device).where(
            Device.user_id == user_id, Device.fingerprint_sha256 == fingerprint
        )
    ).scalar_one_or_none()
    if device is None:
        device = Device(
            user_id=user_id, platform=platform, fingerprint_sha256=fingerprint, pubkey=pubkey
        )
        db.add(device)
    elif device.pubkey is None:
        device.pubkey = pubkey
    elif device.pubkey != pubkey:
        # Key pinning: a known fingerprint can't silently rotate signing keys.
        raise ForbiddenError("device key mismatch for this fingerprint")
    device.last_seen_at = datetime.now(UTC)
    db.flush()
    return device


def submit_kyc(
    db: Session,
    user_id: uuid.UUID,
    full_name: str,
    id_document_type: str,
    id_document_reference: str,
) -> KycRecord:
    """Identity verification submission, gates first withdrawal (threat-model D8).
    Never auto-approved — same pattern as KYB (safety/service.py submit_kyb)."""
    user = get_user(db, user_id)
    record = db.execute(
        select(KycRecord).where(KycRecord.user_id == user_id)
    ).scalar_one_or_none()
    if record is None:
        record = KycRecord(
            user_id=user_id,
            full_name=full_name,
            id_document_type=id_document_type,
            id_document_reference=id_document_reference,
        )
        db.add(record)
    else:
        # Resubmission resets to pending — never self-upgrades to verified.
        record.full_name = full_name
        record.id_document_type = id_document_type
        record.id_document_reference = id_document_reference
        record.status = KycStatus.PENDING
        record.review_note = None
    user.kyc_status = KycStatus.PENDING
    db.flush()
    return record


def review_kyc(
    db: Session, user_id: uuid.UUID, admin_id: uuid.UUID, approve: bool, note: str
) -> KycRecord:
    record = db.execute(
        select(KycRecord).where(KycRecord.user_id == user_id)
    ).scalar_one_or_none()
    if record is None:
        raise NotFoundError("no KYC submission for this user")
    user = get_user(db, user_id)
    record.status = user.kyc_status = KycStatus.VERIFIED if approve else KycStatus.REJECTED
    record.review_note = note
    record.reviewed_by = admin_id
    record.reviewed_at = datetime.now(UTC)
    db.flush()
    return record


def list_pending_kyc(db: Session, limit: int = 50) -> list[KycRecord]:
    return list(
        db.execute(
            select(KycRecord)
            .where(KycRecord.status == KycStatus.PENDING)
            .order_by(KycRecord.submitted_at)
            .limit(limit)
        ).scalars()
    )
