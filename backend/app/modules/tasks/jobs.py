from app.core.celery_app import celery_app
from app.core.db import SessionLocal
from app.modules.tasks import service


@celery_app.task(name="tasks.relist_expired_claims")
def relist_expired_claims() -> int:
    db = SessionLocal()
    try:
        count = service.relist_expired_claims(db)
        db.commit()
        return count
    finally:
        db.close()


@celery_app.task(name="tasks.expire_open_tasks")
def expire_open_tasks() -> int:
    db = SessionLocal()
    try:
        count = service.expire_open_tasks(db)
        db.commit()
        return count
    finally:
        db.close()
