from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "deployflow",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    worker_concurrency=1,
    beat_schedule={
        "cleanup-expired-previews-every-5m": {
            "task": "app.workers.tasks.cleanup_expired_previews_task",
            "schedule": 300.0,
        }
    },
)
