"""Celery app — background jobs + beat schedule.

Run (dev):
    celery -A app.core.celery_app worker -B --pool=solo
(--pool=solo is required on Windows; use prefork on Linux.)
"""

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "porw",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.modules.tasks.jobs",
        "app.modules.attestation.jobs",
        "app.modules.notifications.jobs",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    broker_connection_retry_on_startup=True,
    beat_schedule={
        # Marketplace correctness: no-show claims relist, stale tasks refund.
        "relist-expired-claims": {"task": "tasks.relist_expired_claims", "schedule": 60.0},
        "expire-open-tasks": {"task": "tasks.expire_open_tasks", "schedule": 60.0},
        "expire-capture-sessions": {
            "task": "attestation.expire_stale_sessions",
            "schedule": 300.0,
        },
    },
)
