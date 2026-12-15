import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.deployment import Deployment, Release, RollbackRecord
from app.models.identity import User
from app.schemas.release_phase6 import RollbackCreateRequest
from app.services.audit_service import record_audit_event
from app.services.environment_service import get_environment


def list_rollbacks(db: Session, *, organization_id: uuid.UUID) -> list[RollbackRecord]:
    return (
        db.query(RollbackRecord)
        .filter(RollbackRecord.organization_id == organization_id)
        .order_by(RollbackRecord.created_at.desc())
        .all()
    )


def _find_previous_known_good_release(
    db: Session, *, organization_id: uuid.UUID, environment_id: uuid.UUID, exclude_deployment_id: uuid.UUID
) -> Release | None:
    return (
        db.query(Release)
        .filter(
            Release.organization_id == organization_id,
            Release.environment_id == environment_id,
            Release.status.in_(["ready", "promoted"]),
            Release.deployment_id != exclude_deployment_id,
        )
        .order_by(Release.created_at.desc())
        .first()
    )


def execute_rollback(
    db: Session,
    *,
    organization_id: uuid.UUID,
    environment_id: uuid.UUID,
    failed_deployment_id: uuid.UUID,
    restored_release_id: uuid.UUID | None,
    trigger_mode: str,
    reason: str,
    policy_triggered: str | None,
    actor: User | None,
    ip_address: str | None,
) -> RollbackRecord:
    env = get_environment(db, organization_id=organization_id, environment_id=environment_id)
    failed_dep = (
        db.query(Deployment)
        .filter(Deployment.id == failed_deployment_id, Deployment.organization_id == organization_id)
        .first()
    )
    if failed_dep is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Failed deployment not found.")

    if restored_release_id is not None:
        rel = (
            db.query(Release)
            .filter(Release.id == restored_release_id, Release.organization_id == organization_id)
            .first()
        )
    else:
        rel = _find_previous_known_good_release(
            db, organization_id=organization_id, environment_id=env.id, exclude_deployment_id=failed_dep.id
        )
    if rel is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No previous known-good release found for rollback.",
        )

    if rel.image_id is not None:
        from app.services.devsecops_service import evaluate_security_gate

        evaluate_security_gate(
            db,
            organization_id=organization_id,
            environment_id=env.id,
            image_id=rel.image_id,
            actor=actor,
            ip_address=ip_address,
            raise_on_block=True,
        )

    from app.services.governance_service import enforce_governance_policies

    enforce_governance_policies(
        db,
        organization_id=organization_id,
        operation_type="rollback",
        resource_type="release",
        resource_id=str(rel.id),
        context={
            "environment_type": env.env_type,
            "image_ref": f"release@{rel.image_digest or 'sha256:unknown'}",
            "has_sbom": True,
            "has_provenance": True,
            "privileged": False,
            "has_resource_limits": True,
        },
        actor=actor,
        ip_address=ip_address,
    )

    restored_dep = Deployment(
        organization_id=organization_id,
        environment_id=env.id,
        pipeline_id=None,
        image_id=rel.image_id,
        image_digest=rel.image_digest,
        canonical_image_ref=rel.canonical_image_ref,
        target_type="multi_target",
        rollout_strategy="sequential",
        status="succeeded",
        approval_status="not_required",
        deployed_by=actor.id if actor else failed_dep.deployed_by,
        deployment_logs=f"Rollback to {rel.version_tag} ({trigger_mode})",
    )
    db.add(restored_dep)
    db.flush()

    rec = RollbackRecord(
        organization_id=organization_id,
        environment_id=env.id,
        failed_deployment_id=failed_dep.id,
        restored_release_id=rel.id,
        restored_deployment_id=restored_dep.id,
        trigger_mode=trigger_mode,
        reason=reason,
        policy_triggered=policy_triggered,
        target_results_json=[{"status": "succeeded", "image_digest": rel.image_digest}],
        status="succeeded",
        executed_by=actor.id if actor else None,
        completed_at=datetime.now(timezone.utc),
    )
    db.add(rec)
    db.flush()

    record_audit_event(
        db,
        action="deployment.rollback.executed",
        resource_type="rollback_record",
        resource_id=str(rec.id),
        organization_id=organization_id,
        actor_user_id=actor.id if actor else None,
        ip_address=ip_address,
        metadata={"trigger_mode": trigger_mode, "restored_release_id": str(rel.id)},
    )
    db.commit()
    db.refresh(rec)
    return rec


def create_manual_rollback(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: RollbackCreateRequest,
    actor: User,
    ip_address: str | None,
) -> RollbackRecord:
    return execute_rollback(
        db,
        organization_id=organization_id,
        environment_id=payload.environment_id,
        failed_deployment_id=payload.failed_deployment_id,
        restored_release_id=payload.restored_release_id,
        trigger_mode="manual",
        reason=payload.reason,
        policy_triggered=None,
        actor=actor,
        ip_address=ip_address,
    )


def trigger_automatic_rollback(
    db: Session,
    *,
    organization_id: uuid.UUID,
    environment_id: uuid.UUID,
    failed_deployment_id: uuid.UUID,
    policy_triggered: str,
    actor: User | None,
    ip_address: str | None,
) -> RollbackRecord | None:
    rel = _find_previous_known_good_release(
        db, organization_id=organization_id, environment_id=environment_id, exclude_deployment_id=failed_deployment_id
    )
    if rel is None:
        return None
    return execute_rollback(
        db,
        organization_id=organization_id,
        environment_id=environment_id,
        failed_deployment_id=failed_deployment_id,
        restored_release_id=rel.id,
        trigger_mode="automatic",
        reason=f"Automatic rollback triggered by {policy_triggered}",
        policy_triggered=policy_triggered,
        actor=actor,
        ip_address=ip_address,
    )
