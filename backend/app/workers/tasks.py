import uuid

from app.database.session import SessionLocal
from app.models.identity import Organization
from app.services import preview_service
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks.cleanup_expired_previews_task")
def cleanup_expired_previews_task() -> dict[str, int]:
    """Scheduled task that cleans up expired ephemeral previews per organization."""
    cleaned_total = 0
    orgs_checked = 0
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
