import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.notifications.models import PushToken
from app.modules.users.models import DevicePlatform

log = logging.getLogger(__name__)


def register_token(
    db: Session, user_id: uuid.UUID, token: str, platform: DevicePlatform
) -> PushToken:
    row = db.execute(
        select(PushToken).where(PushToken.user_id == user_id)
    ).scalar_one_or_none()
    if row is None:
        row = PushToken(user_id=user_id, token=token, platform=platform)
        db.add(row)
    else:
        row.token = token
        row.platform = platform
    db.flush()
    return row


def notify(
    db: Session, user_id: uuid.UUID, title: str, body: str, data: dict | None = None
) -> bool:
    """Best-effort push. Notification loss must NEVER break the business flow that
    triggered it — enqueue failures are logged and swallowed."""
    row = db.execute(
        select(PushToken).where(PushToken.user_id == user_id)
    ).scalar_one_or_none()
    if row is None:
        return False
    try:
        _enqueue(row.token, title, body, data or {})
    except Exception:
        log.exception("push enqueue failed for user %s", user_id)
        return False
    return True


def _enqueue(token: str, title: str, body: str, data: dict) -> None:
    from app.modules.notifications.jobs import send_push

    send_push.delay(token, title, body, data)
