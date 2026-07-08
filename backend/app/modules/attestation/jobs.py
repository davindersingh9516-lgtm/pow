from app.core.celery_app import celery_app
from app.core.db import SessionLocal
from app.modules.attestation import service


@celery_app.task(name="attestation.expire_stale_sessions")
def expire_stale_sessions() -> int:
    db = SessionLocal()
    try:
        count = service.expire_stale_sessions(db)
        db.commit()
        return count
    finally:
        db.close()
