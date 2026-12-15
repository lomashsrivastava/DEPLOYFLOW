import json
import uuid
from datetime import datetime, timezone
from typing import Any

from redis import Redis

from app.core.config import get_settings
from app.database.session import SessionLocal
from app.models.identity import Organization
from app.services import preview_service
from app.workers.celery_app import celery_app

_LOCK_KEY = "deployflow:lock:preview_ttl_cleanup"
_WORKER_HB_KEY = "deployflow:celery:worker_heartbeat"
_BEAT_HB_KEY = "deployflow:celery:beat_heartbeat"
_STALE_AFTER_SECONDS = 600


def _redis_client() -> Redis:
    settings = get_settings()
    return Redis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=2, socket_timeout=2)


def record_worker_heartbeat(*, source: str = "worker") -> None:
    try:
        r = _redis_client()
        now_iso = datetime.now(timezone.utc).isoformat()
        r.set(_WORKER_HB_KEY, json.dumps({"timestamp": now_iso, "source": source}), ex=_STALE_AFTER_SECONDS * 2)
        if source == "celery-beat":
            r.set(_BEAT_HB_KEY, json.dumps({"timestamp": now_iso}), ex=_STALE_AFTER_SECONDS * 2)
    except Exception:
        pass


def get_celery_operational_health() -> dict[str, Any]:
    """Inspect Redis heartbeats and Beat schedule configuration without hardcoding live status."""
    schedule_registered = "cleanup-expired-previews-every-5m" in (celery_app.conf.beat_schedule or {})
    try:
        r = _redis_client()
        r.ping()
    except Exception:
        return {
            "scheduler_status": "unavailable",
            "worker_status": "unavailable",
            "schedule_registered": schedule_registered,
            "detail": "Redis broker unreachable; cannot verify Celery worker/scheduler state.",
        }

    now = datetime.now(timezone.utc)

    def _eval_hb(key: str, default_when_missing: str) -> tuple[str, str | None]:
        raw = r.get(key)
        if not raw:
            return default_when_missing, None
        try:
            data = json.loads(raw)
            ts = datetime.fromisoformat(data["timestamp"])
            age = (now - ts).total_seconds()
            return ("running" if age <= _STALE_AFTER_SECONDS else "stale"), data["timestamp"]
        except Exception:
            return "unknown", None

    worker_status, worker_ts = _eval_hb(_WORKER_HB_KEY, "unavailable")
    scheduler_status, beat_ts = _eval_hb(_BEAT_HB_KEY, "configured" if schedule_registered else "unavailable")

    return {
        "scheduler_status": scheduler_status,
        "worker_status": worker_status,
        "schedule_registered": schedule_registered,
        "last_worker_heartbeat": worker_ts,
        "last_beat_heartbeat": beat_ts,
        "detail": (
            f"Beat schedule configured={schedule_registered}; scheduler={scheduler_status}, worker={worker_status}"
        ),
    }


@celery_app.task(name="app.workers.tasks.cleanup_expired_previews_task", bind=True, max_retries=3)
def cleanup_expired_previews_task(self=None) -> dict[str, Any]:
    """Idempotent scheduled task that cleans up expired ephemeral previews per organization."""
    r = None
    lock_acquired = False
    try:
        r = _redis_client()
        lock_acquired = bool(r.set(_LOCK_KEY, "1", nx=True, ex=240))
    except Exception:
        lock_acquired = True

    if not lock_acquired:
        return {"organizations_checked": 0, "previews_cleaned": 0, "skipped": "lock_held"}

    cleaned_total = 0
    orgs_checked = 0
    try:
        record_worker_heartbeat(source="celery-beat")
        with SessionLocal() as db:
            org_ids = [row[0] for row in db.query(Organization.id).all()]
            for org_id in org_ids:
                orgs_checked += 1
                cleaned = preview_service.cleanup_expired_previews(
                    db,
                    organization_id=org_id if isinstance(org_id, uuid.UUID) else uuid.UUID(str(org_id)),
                    actor=None,
                    ip_address="celery-beat",
                )
                cleaned_total += len(cleaned)
        return {"organizations_checked": orgs_checked, "previews_cleaned": cleaned_total}
    finally:
        if r is not None:
            try:
                r.delete(_LOCK_KEY)
            except Exception:
                pass
