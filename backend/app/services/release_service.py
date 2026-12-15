import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.deployment import (
    Deployment,
    DeploymentTarget,
    Release,
    ReleasePromotion,
)
from app.models.github import Repository
from app.models.identity import User
from app.schemas.release_phase6 import (
    ReleaseCreateRequest,
    ReleasePromoteRequest,
    ReleaseUpdateRequest,
)
from app.services.audit_service import record_audit_event
from app.services.deployment_orchestration_service import _validate_immutable_image
from app.services.environment_service import get_environment


def list_releases(db: Session, *, organization_id: uuid.UUID) -> list[Release]:
    return (
        db.query(Release)
        .filter(Release.organization_id == organization_id)
        .order_by(Release.created_at.desc())
        .all()
    )


def get_release(db: Session, *, organization_id: uuid.UUID, release_id: uuid.UUID) -> Release:
    rel = db.query(Release).filter(Release.id == release_id, Release.organization_id == organization_id).first()
    if rel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Release not found.")
    return rel


def create_release(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: ReleaseCreateRequest,
    actor: User,
    ip_address: str | None,
) -> Release:
    repo = (
        db.query(Repository)
        .filter(Repository.id == payload.repository_id, Repository.organization_id == organization_id)
        .first()
    )
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found.")

    image = _validate_immutable_image(db, organization_id=organization_id, image_id=payload.image_id)
    if payload.environment_id is not None:
        get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)

    canonical_ref = image.canonical_ref or f"{image.registry}/{image.image_name}@{image.digest}"
    rel = Release(
        organization_id=organization_id,
        environment_id=payload.environment_id,
        deployment_id=payload.deployment_id,
        repository_id=repo.id,
        pipeline_execution_id=payload.pipeline_execution_id,
        image_id=image.id,
        version_tag=payload.version_tag.strip(),
        image_digest=image.digest,
        canonical_image_ref=canonical_ref,
        commit_sha=image.commit_sha,
        release_notes=payload.release_notes,
        status="draft",
        sbom_verified=bool(image.sbom_json or image.sbom_artifact_path),
        is_current=False,
        created_by=actor.id,
    )
    db.add(rel)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A release with this version_tag already exists for this repository.",
        )

    record_audit_event(
        db,
        action="release.created",
        resource_type="release",
        resource_id=str(rel.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"version_tag": rel.version_tag, "image_digest": rel.image_digest},
    )
    db.commit()
    db.refresh(rel)
    return rel


def update_release(
    db: Session,
    *,
    organization_id: uuid.UUID,
    release_id: uuid.UUID,
    payload: ReleaseUpdateRequest,
    actor: User,
    ip_address: str | None,
) -> Release:
    rel = get_release(db, organization_id=organization_id, release_id=release_id)
    if rel.status == "archived":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Archived releases cannot be modified.")
    rel.release_notes = payload.release_notes
    record_audit_event(
        db,
        action="release.updated",
        resource_type="release",
        resource_id=str(rel.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rel)
    return rel


def mark_release_ready(
    db: Session, *, organization_id: uuid.UUID, release_id: uuid.UUID, actor: User, ip_address: str | None
) -> Release:
    rel = get_release(db, organization_id=organization_id, release_id=release_id)
    if rel.status == "archived":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Archived releases cannot be marked ready.")
    rel.status = "ready"
    record_audit_event(
        db,
        action="release.marked_ready",
        resource_type="release",
        resource_id=str(rel.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rel)
    return rel


def archive_release(
    db: Session, *, organization_id: uuid.UUID, release_id: uuid.UUID, actor: User, ip_address: str | None
) -> Release:
    rel = get_release(db, organization_id=organization_id, release_id=release_id)
    rel.status = "archived"
    rel.is_current = False
    record_audit_event(
        db,
        action="release.archived",
        resource_type="release",
        resource_id=str(rel.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rel)
    return rel


def promote_release(
    db: Session,
    *,
    organization_id: uuid.UUID,
    release_id: uuid.UUID,
    payload: ReleasePromoteRequest,
    actor: User,
    ip_address: str | None,
) -> ReleasePromotion:
    rel = get_release(db, organization_id=organization_id, release_id=release_id)
    if rel.status == "archived":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Archived releases cannot be promoted.")
    if rel.image_id is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Release has no verified image.")
    image = _validate_immutable_image(db, organization_id=organization_id, image_id=rel.image_id)
    target_env = get_environment(db, organization_id=organization_id, environment_id=payload.target_environment_id)
    if target_env.is_archived:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot promote to an archived environment.")

    from app.services.devsecops_service import evaluate_security_gate

    evaluate_security_gate(
        db,
        organization_id=organization_id,
        environment_id=target_env.id,
        image_id=image.id,
        actor=actor,
        ip_address=ip_address,
        raise_on_block=True,
    )

    from app.services.governance_service import enforce_governance_policies

    enforce_governance_policies(
        db,
        organization_id=organization_id,
        operation_type="release_promotion",
        resource_type="release",
        resource_id=str(rel.id),
        context={
            "environment_type": target_env.env_type,
            "image_ref": image.canonical_ref or f"{image.registry}/{image.image_name}@{image.digest}",
            "registry": image.registry,
            "has_sbom": bool(image.sbom_json or image.sbom_artifact_path),
            "has_provenance": True,
            "privileged": False,
            "has_resource_limits": True,
        },
        actor=actor,
        ip_address=ip_address,
    )

    targets = (
        db.query(DeploymentTarget)
        .filter(
            DeploymentTarget.organization_id == organization_id,
            DeploymentTarget.environment_id == target_env.id,
            DeploymentTarget.is_enabled.is_(True),
        )
        .all()
    )
    target_ids = payload.target_ids if payload.target_ids else [t.id for t in targets]

    dep = Deployment(
        organization_id=organization_id,
        environment_id=target_env.id,
        pipeline_id=None,
        image_id=image.id,
        image_digest=image.digest,
        canonical_image_ref=image.canonical_ref,
        target_type="multi_target",
        rollout_strategy="sequential",
        status="pending_approval" if target_env.requires_approval else "succeeded",
        approval_status="pending_approval" if target_env.requires_approval else "not_required",
        deployed_by=actor.id,
        deployment_logs=f"Promoted release {rel.version_tag} to {target_env.name} ({len(target_ids)} target(s)).",
    )
    db.add(dep)
    db.flush()

    if target_env.requires_approval:
        promo_status = "pending_approval"
    else:
        db.query(Release).filter(
            Release.organization_id == organization_id,
            Release.environment_id == target_env.id,
            Release.is_current.is_(True),
        ).update({"is_current": False})
        rel.environment_id = target_env.id
        rel.deployment_id = dep.id
        rel.status = "promoted"
        rel.is_current = True
        promo_status = "succeeded"

    promo = ReleasePromotion(
        organization_id=organization_id,
        release_id=rel.id,
        source_environment_id=rel.environment_id,
        target_environment_id=target_env.id,
        deployment_id=dep.id,
        image_digest=image.digest,
        status=promo_status,
        comment=payload.comment,
        promoted_by=actor.id,
    )
    db.add(promo)
    db.flush()

    record_audit_event(
        db,
        action="release.promoted",
        resource_type="release_promotion",
        resource_id=str(promo.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={
            "release_id": str(rel.id),
            "target_environment_id": str(target_env.id),
            "image_digest": image.digest,
            "status": promo_status,
        },
    )
    db.commit()
    db.refresh(promo)
    return promo


def list_release_promotions(
    db: Session, *, organization_id: uuid.UUID, release_id: uuid.UUID
) -> list[ReleasePromotion]:
    get_release(db, organization_id=organization_id, release_id=release_id)
    return (
        db.query(ReleasePromotion)
        .filter(ReleasePromotion.organization_id == organization_id, ReleasePromotion.release_id == release_id)
        .order_by(ReleasePromotion.created_at.desc())
        .all()
    )


def compare_releases(
    db: Session, *, organization_id: uuid.UUID, base_release_id: uuid.UUID, target_release_id: uuid.UUID
) -> dict:
    base = get_release(db, organization_id=organization_id, release_id=base_release_id)
    target = get_release(db, organization_id=organization_id, release_id=target_release_id)
    return {
        "base_release_id": str(base.id),
        "target_release_id": str(target.id),
        "base_version_tag": base.version_tag,
        "target_version_tag": target.version_tag,
        "base_image_digest": base.image_digest,
        "target_image_digest": target.image_digest,
        "digest_changed": base.image_digest != target.image_digest,
        "commit_changed": base.commit_sha != target.commit_sha,
        "base_commit_sha": base.commit_sha,
        "target_commit_sha": target.commit_sha,
        "repository_changed": base.repository_id != target.repository_id,
    }
