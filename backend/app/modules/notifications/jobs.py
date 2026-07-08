import httpx

from app.core.celery_app import celery_app

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"


@celery_app.task(name="notifications.send_push", bind=True, max_retries=3, default_retry_delay=30)
def send_push(self, token: str, title: str, body: str, data: dict) -> None:
    try:
        resp = httpx.post(
            EXPO_PUSH_URL,
            json={"to": token, "title": title, "body": body, "data": data},
            timeout=10.0,
        )
    except httpx.HTTPError as exc:
        raise self.retry(exc=exc) from exc
    if resp.status_code >= 500:
        raise self.retry()
