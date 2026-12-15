import re
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.github import Repository
from app.models.identity import User
from app.models.preview import PreviewEnvironment
from app.schemas.preview_phase15 import PreviewCreateRequest, PreviewWebhookEventRequest
from app.services.audit_service import record_audit_event
from app.services.deployment_orchestration_service import _validate_immutable_image

MAX_CONCURRENT_PREVIEWS = 5
ACTIVE_PREVIEW_STATUSES = ("pending", "provisioning", "building", "deploying", "ready")


def list_previews(db: Session, *, organization_id: uuid.UUID) -> list[PreviewEnvironment]:
    return (
        db.query(PreviewEnvironment)
        .filter(PreviewEnvironment.organization_id == organization_id)
        .order_by(PreviewEnvironment.created_at.desc())
        .all()
    )


def get_preview(db: Session, *, organization_id: uuid.UUID, preview_id: uuid.UUID) -> PreviewEnvironment:
    prev = (
        db.query(PreviewEnvironment)
        .filter(PreviewEnvironment.id == preview_id, PreviewEnvironment.organization_id == organization_id)
        .first()
    )
    if prev is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Preview environment not found.")
    return prev


def _safe_slug(val: str) -> str:
    return re.sub(r"[^a-z0-9-]", "-", val.lower())[:40].strip("-") or "pr"


def create_or_update_preview(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: PreviewCreateRequest,
    actor: User | None,
    ip_address: str | None,
) -> PreviewEnvironment:
    repo = (
        db.query(Repository)
        .filter(Repository.id == payload.repository_id, Repository.organization_id == organization_id)
        .first()
    )
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found.")

    if payload.is_fork_pr and payload.adapter_type != "mock_sandbox":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Fork pull requests are restricted to isolated mock_sandbox previews without organization secrets.",
        )

    img_digest: str | None = None
    if payload.image_id is not None:
        img = _validate_immutable_image(db, organization_id=organization_id, image_id=payload.image_id)
        img_digest = img.digest
        from app.services.devsecops_service import evaluate_security_gate

        evaluate_security_gate(
            db,
            organization_id=organization_id,
            environment_id=None,
            image_id=img.id,
            actor=actor,
            ip_address=ip_address,
            raise_on_block=True,
        )

    existing = (
        db.query(PreviewEnvironment)
        .filter(
            PreviewEnvironment.organization_id == organization_id,
            PreviewEnvironment.repository_id == repo.id,
            PreviewEnvironment.pr_number == payload.pr_number,
        )
        .first()
    )

    if existing is None:
        active_count = (
            db.query(PreviewEnvironment)
            .filter(
                PreviewEnvironment.organization_id == organization_id,
                PreviewEnvironment.status.in_(ACTIVE_PREVIEW_STATUSES),
            )
            .count()
        )
        if active_count >= MAX_CONCURRENT_PREVIEWS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Organization preview quota reached ({MAX_CONCURRENT_PREVIEWS} active previews).",
            )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=payload.ttl_minutes)
    slug = _safe_slug(f"pr-{payload.pr_number}-{payload.branch}")
    preview_url = f"https://{slug}.{str(organization_id)[:8]}.preview.deployflow.local"

    if existing is None:
        prev = PreviewEnvironment(
            organization_id=organization_id,
            repository_id=repo.id,
            pr_number=payload.pr_number,
            branch=payload.branch.strip(),
            commit_sha=payload.commit_sha.lower(),
            is_fork_pr=payload.is_fork_pr,
            secrets_isolated=True,
            image_id=payload.image_id,
            image_digest=img_digest,
            adapter_type=payload.adapter_type,
            execution_mode="simulated",
            preview_url=preview_url,
            status="ready",
            cleanup_status="none",
            ttl_minutes=payload.ttl_minutes,
            expires_at=expires_at,
            created_by=actor.id if actor else None,
        )
        db.add(prev)
    else:
        prev = existing
        prev.branch = payload.branch.strip()
        prev.commit_sha = payload.commit_sha.lower()
        prev.is_fork_pr = payload.is_fork_pr
        prev.secrets_isolated = True
        prev.image_id = payload.image_id
        prev.image_digest = img_digest
        prev.status = "ready"
        prev.cleanup_status = "none"
        prev.cleaned_at = None
        prev.expires_at = expires_at
        prev.preview_url = preview_url

    db.flush()
    record_audit_event(
        db,
        action="preview.provisioned",
        resource_type="preview_environment",
        resource_id=str(prev.id),
        organization_id=organization_id,
        actor_user_id=actor.id if actor else None,
        ip_address=ip_address,
        metadata={"pr_number": prev.pr_number, "commit_sha": prev.commit_sha, "is_fork_pr": prev.is_fork_pr},
    )
    db.commit()
    db.refresh(prev)
    return prev


def cleanup_preview(
    db: Session,
    *,
    organization_id: uuid.UUID,
    preview_id: uuid.UUID,
    actor: User | None,
    ip_address: str | None,
    simulate_failure: bool = False,
) -> PreviewEnvironment:
    prev = get_preview(db, organization_id=organization_id, preview_id=preview_id)
    if prev.status == "cleaned" and prev.cleanup_status == "cleaned":
        return prev

    if simulate_failure:
        prev.status = "cleanup_failed"
        prev.cleanup_status = "failed"
        prev.error_summary = "Simulated adapter cleanup failure; manual retry required."
    else:
        prev.status = "cleaned"
        prev.cleanup_status = "cleaned"
        prev.cleaned_at = datetime.now(timezone.utc)
        prev.error_summary = None

    record_audit_event(
        db,
        action="preview.cleanup",
        resource_type="preview_environment",
        resource_id=str(prev.id),
        organization_id=organization_id,
        actor_user_id=actor.id if actor else None,
        ip_address=ip_address,
        metadata={"status": prev.status, "cleanup_status": prev.cleanup_status},
    )
    db.commit()
    db.refresh(prev)
    return prev


def cleanup_expired_previews(
    db: Session, *, organization_id: uuid.UUID, actor: User | None, ip_address: str | None
) -> list[PreviewEnvironment]:
    now = datetime.now(timezone.utc)
    expired = (
        db.query(PreviewEnvironment)
        .filter(
            PreviewEnvironment.organization_id == organization_id,
            PreviewEnvironment.status.in_(ACTIVE_PREVIEW_STATUSES),
            PreviewEnvironment.expires_at <= now,
        )
        .all()
    )
    cleaned: list[PreviewEnvironment] = []
    for prev in expired:
        cleaned.append(cleanup_preview(db, organization_id=organization_id, preview_id=prev.id, actor=actor, ip_address=ip_address))
    return cleaned


def handle_pr_webhook_event(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: PreviewWebhookEventRequest,
    actor: User | None,
    ip_address: str | None,
) -> PreviewEnvironment | None:
    if payload.action in {"opened", "reopened", "synchronize"}:
        return create_or_update_preview(
            db,
            organization_id=organization_id,
            payload=PreviewCreateRequest(
                repository_id=payload.repository_id,
                pr_number=payload.pr_number,
                branch=payload.branch,
                commit_sha=payload.commit_sha,
                is_fork_pr=payload.is_fork_pr,
                adapter_type="mock_sandbox",
            ),
            actor=actor,
            ip_address=ip_address,
        )

    existing = (
        db.query(PreviewEnvironment)
        .filter(
            PreviewEnvironment.organization_id == organization_id,
            PreviewEnvironment.repository_id == payload.repository_id,
            PreviewEnvironment.pr_number == payload.pr_number,
        )
        .first()
    )
    if existing is None:
        return None
    return cleanup_preview(db, organization_id=organization_id, preview_id=existing.id, actor=actor, ip_address=ip_address)
