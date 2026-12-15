import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.models.deployment import (
    ContainerImage,
    Deployment,
    DeploymentApproval,
    DeploymentEnvironment,
    DeploymentTarget,
    DeploymentTargetExecution,
)
from app.models.identity import User
from app.schemas.deployment_phase5 import ApprovalDecisionRequest, DeploymentCreateRequest
from app.services.audit_service import record_audit_event
from app.services.environment_service import get_decrypted_secrets_for_execution, get_environment
from app.services.target_adapter_service import MockSandboxAdapter

SHA_TAG_PATTERN = re.compile(r"^sha-[0-9a-f]{40}$")
DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")


def _scrub_secret_values(text: str, secrets: dict[str, str]) -> str:
    cleaned = redact_secrets(text)
    for val in secrets.values():
        if val and len(val) >= 4:
            cleaned = cleaned.replace(val, "[REDACTED]")
    return cleaned


def _validate_immutable_image(db: Session, *, organization_id: uuid.UUID, image_id: uuid.UUID) -> ContainerImage:
    image = (
        db.query(ContainerImage)
        .filter(ContainerImage.id == image_id, ContainerImage.organization_id == organization_id)
        .first()
    )
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Container image not found.")
    if image.tag == "latest" or not SHA_TAG_PATTERN.match(image.tag or ""):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Deployments must use an immutable sha-<40-hex> image tag; mutable tags such as 'latest' are blocked.",
        )
    if not image.digest_verified or not DIGEST_PATTERN.match(image.digest or ""):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Image digest is not verified. Only digest-verified images (@sha256:...) may be deployed.",
        )
    return image


def list_deployments(
    db: Session, *, organization_id: uuid.UUID, environment_id: uuid.UUID | None = None
) -> list[Deployment]:
    q = db.query(Deployment).filter(Deployment.organization_id == organization_id)
    if environment_id is not None:
        q = q.filter(Deployment.environment_id == environment_id)
    return q.order_by(Deployment.created_at.desc()).limit(100).all()


def get_deployment_with_targets(
    db: Session, *, organization_id: uuid.UUID, deployment_id: uuid.UUID
) -> tuple[Deployment, list[DeploymentTargetExecution]]:
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == organization_id)
        .first()
    )
    if dep is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    targets = (
        db.query(DeploymentTargetExecution)
        .filter(
            DeploymentTargetExecution.deployment_id == deployment_id,
            DeploymentTargetExecution.organization_id == organization_id,
        )
        .order_by(DeploymentTargetExecution.execution_order.asc())
        .all()
    )
    return dep, targets


def _execute_targets_for_deployment(
    db: Session,
    *,
    dep: Deployment,
    env: DeploymentEnvironment,
    actor_id: uuid.UUID | None,
) -> Deployment:
    target_execs = (
        db.query(DeploymentTargetExecution)
        .filter(
            DeploymentTargetExecution.deployment_id == dep.id,
            DeploymentTargetExecution.organization_id == dep.organization_id,
        )
        .order_by(DeploymentTargetExecution.execution_order.asc())
        .all()
    )
    targets_by_id = {
        t.id: t
        for t in db.query(DeploymentTarget)
        .filter(DeploymentTarget.organization_id == dep.organization_id)
        .all()
    }
    secrets = get_decrypted_secrets_for_execution(
        db, organization_id=dep.organization_id, environment_id=env.id
    )
    env_vars = {str(k): str(v) for k, v in (env.variables_json or {}).items()}
    adapter = MockSandboxAdapter()

    dep.status = "running"
    dep.started_at = datetime.now(timezone.utc)
    db.flush()

    def _run_one(te: DeploymentTargetExecution) -> dict[str, Any]:
        target = targets_by_id.get(te.target_id)
        if target is None or not target.is_enabled:
            return {"succeeded": False, "logs": "[adapter] Target missing or disabled.", "error_summary": "Target disabled"}
        res = adapter.deploy(
            target=target,
            canonical_image_ref=dep.canonical_image_ref or f"{dep.image_digest}",
            env_vars=env_vars,
            secrets=secrets,
        )
        if (target.config_json or {}).get("note"):
            res["logs"] = f"{res.get('logs', '')}\n[note] {(target.config_json or {})['note']}"
        return res

    results: list[tuple[DeploymentTargetExecution, dict[str, Any]]] = []
    if dep.rollout_strategy == "bounded_parallel" and len(target_execs) > 1:
        with ThreadPoolExecutor(max_workers=min(3, len(target_execs))) as pool:
            futs = [(te, pool.submit(_run_one, te)) for te in target_execs]
            for te, fut in futs:
                results.append((te, fut.result()))
    else:
        for te in target_execs:
            results.append((te, _run_one(te)))

    succeeded_count = 0
    failed_count = 0
    combined_logs: list[str] = []
    now = datetime.now(timezone.utc)

    for te, res in results:
        te.started_at = dep.started_at
        te.finished_at = now
        scrubbed_log = _scrub_secret_values(str(res.get("logs") or ""), secrets)
        te.logs = scrubbed_log
        combined_logs.append(f"=== Target: {te.target_name} ({te.target_type}) ===\n{scrubbed_log}")
        if res.get("succeeded"):
            te.status = "succeeded"
            succeeded_count += 1
            t_row = targets_by_id.get(te.target_id)
            if t_row is not None:
                t_row.last_deployed_at = now
        else:
            te.status = "failed"
            te.error_summary = _scrub_secret_values(str(res.get("error_summary") or "Target deployment failed"), secrets)
            failed_count += 1

    dep.finished_at = now
    dep.deployment_logs = "\n\n".join(combined_logs)
    if failed_count == 0:
        dep.status = "succeeded"
        dep.failure_reason = None
    elif succeeded_count > 0:
        dep.status = "partially_succeeded"
        dep.failure_reason = f"{failed_count} of {len(results)} targets failed."
    else:
        dep.status = "failed"
        dep.failure_reason = "All deployment targets failed."

    record_audit_event(
        db,
        action="deployment.dispatched",
        resource_type="deployment",
        resource_id=str(dep.id),
        organization_id=dep.organization_id,
        actor_user_id=actor_id,
        metadata={"status": dep.status, "succeeded": succeeded_count, "failed": failed_count},
    )
    db.commit()
    db.refresh(dep)
    return dep


def create_deployment(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: DeploymentCreateRequest,
    actor: User,
    ip_address: str | None,
) -> Deployment:
    if payload.idempotency_key:
        existing = (
            db.query(Deployment)
            .filter(
                Deployment.organization_id == organization_id,
                Deployment.idempotency_key == payload.idempotency_key,
            )
            .first()
        )
        if existing is not None:
            return existing

    env = get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)
    if env.is_archived:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Archived environments cannot accept new deployments.",
        )

    active_count = (
        db.query(Deployment)
        .filter(
            Deployment.organization_id == organization_id,
            Deployment.environment_id == env.id,
            Deployment.status.in_(["queued", "running", "deploying"]),
        )
        .count()
    )
    if active_count >= env.max_concurrent_deployments:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Environment concurrency limit reached.",
        )

    image = _validate_immutable_image(db, organization_id=organization_id, image_id=payload.image_id)
    from app.services.devsecops_service import evaluate_security_gate

    evaluate_security_gate(
        db,
        organization_id=organization_id,
        environment_id=env.id,
        image_id=image.id,
        actor=actor,
        ip_address=ip_address,
        raise_on_block=True,
    )
    canonical_ref = image.canonical_ref or f"{image.registry}/{image.image_name}@{image.digest}"

    unique_target_ids = list(dict.fromkeys(payload.target_ids))
    targets = (
        db.query(DeploymentTarget)
        .filter(
            DeploymentTarget.organization_id == organization_id,
            DeploymentTarget.environment_id == env.id,
            DeploymentTarget.id.in_(unique_target_ids),
        )
        .all()
    )
    if len(targets) != len(unique_target_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more deployment targets were not found in this environment.",
        )
    if any(not t.is_enabled for t in targets):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot deploy to a disabled target.",
        )

    from app.services.governance_service import enforce_governance_policies

    enforce_governance_policies(
        db,
        organization_id=organization_id,
        operation_type="deployment",
        resource_type="deployment_environment",
        resource_id=str(env.id),
        context={
            "environment_type": env.env_type,
            "image_ref": canonical_ref,
            "registry": image.registry,
            "has_sbom": bool(image.sbom_json or image.sbom_artifact_path),
            "has_provenance": True,
            "privileged": False,
            "has_resource_limits": True,
        },
        actor=actor,
        ip_address=ip_address,
    )

    requires_approval = env.requires_approval
    initial_status = "pending_approval" if requires_approval else "queued"
    approval_status = "pending_approval" if requires_approval else "not_required"
    expires_at = (
        datetime.now(timezone.utc) + timedelta(minutes=payload.approval_ttl_minutes)
        if requires_approval
        else None
    )

    dep = Deployment(
        organization_id=organization_id,
        environment_id=env.id,
        image_id=image.id,
        pipeline_id=payload.pipeline_id,
        target_type="multi_target" if len(targets) > 1 else targets[0].target_type,
        status=initial_status,
        image_digest=image.digest,
        canonical_image_ref=canonical_ref,
        approval_status=approval_status,
        approval_expires_at=expires_at,
        rollout_strategy=payload.rollout_strategy,
        idempotency_key=payload.idempotency_key,
        deployed_by=actor.id,
    )
    db.add(dep)
    db.flush()

    targets_map = {t.id: t for t in targets}
    for idx, tid in enumerate(unique_target_ids, start=1):
        t = targets_map[tid]
        db.add(
            DeploymentTargetExecution(
                organization_id=organization_id,
                deployment_id=dep.id,
                target_id=t.id,
                target_name=t.name,
                target_type=t.target_type,
                status="queued",
                execution_order=idx,
            )
        )

    record_audit_event(
        db,
        action="deployment.created",
        resource_type="deployment",
        resource_id=str(dep.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={
            "environment": env.name,
            "canonical_image_ref": canonical_ref,
            "requires_approval": requires_approval,
            "target_count": len(targets),
        },
    )
    db.commit()
    db.refresh(dep)

    if not requires_approval and payload.execute_now:
        return _execute_targets_for_deployment(db, dep=dep, env=env, actor_id=actor.id)
    return dep


def list_pending_approvals(db: Session, *, organization_id: uuid.UUID) -> list[Deployment]:
    return (
        db.query(Deployment)
        .filter(
            Deployment.organization_id == organization_id,
            Deployment.approval_status == "pending_approval",
            Deployment.status == "pending_approval",
        )
        .order_by(Deployment.created_at.desc())
        .all()
    )


def list_deployment_approvals(
    db: Session, *, organization_id: uuid.UUID, deployment_id: uuid.UUID
) -> list[DeploymentApproval]:
    get_deployment_with_targets(db, organization_id=organization_id, deployment_id=deployment_id)
    return (
        db.query(DeploymentApproval)
        .filter(
            DeploymentApproval.organization_id == organization_id,
            DeploymentApproval.deployment_id == deployment_id,
        )
        .order_by(DeploymentApproval.decided_at.desc())
        .all()
    )


def decide_deployment_approval(
    db: Session,
    *,
    organization_id: uuid.UUID,
    deployment_id: uuid.UUID,
    decision: str,
    payload: ApprovalDecisionRequest,
    reviewer: User,
    ip_address: str | None,
) -> Deployment:
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == organization_id)
        .with_for_update()
        .first()
    )
    if dep is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    if dep.approval_status != "pending_approval" or dep.status != "pending_approval":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Deployment approval is already '{dep.approval_status}' and cannot be decided again.",
        )

    now = datetime.now(timezone.utc)
    if dep.approval_expires_at is not None and dep.approval_expires_at < now:
        dep.approval_status = "expired"
        dep.status = "cancelled"
        dep.failure_reason = "Approval window expired."
        db.add(
            DeploymentApproval(
                organization_id=organization_id,
                deployment_id=dep.id,
                reviewer_id=reviewer.id,
                decision="expired",
                comment="Approval window expired before decision.",
                expires_at=dep.approval_expires_at,
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approval request has expired.",
        )

    env = get_environment(db, organization_id=organization_id, environment_id=dep.environment_id)
    if decision == "approved" and dep.deployed_by == reviewer.id and not env.allow_self_approval:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-approval is prohibited by environment policy.",
        )

    db.add(
        DeploymentApproval(
            organization_id=organization_id,
            deployment_id=dep.id,
            reviewer_id=reviewer.id,
            decision=decision,
            comment=payload.comment,
            expires_at=dep.approval_expires_at,
            policy_snapshot_json={
                "requires_approval": env.requires_approval,
                "allow_self_approval": env.allow_self_approval,
            },
        )
    )

    if decision == "rejected":
        dep.approval_status = "rejected"
        dep.status = "failed"
        dep.failure_reason = f"Rejected by reviewer: {payload.comment or 'no comment'}"
        dep.finished_at = now
        record_audit_event(
            db,
            action="deployment.rejected",
            resource_type="deployment",
            resource_id=str(dep.id),
            organization_id=organization_id,
            actor_user_id=reviewer.id,
            ip_address=ip_address,
            metadata={"comment": payload.comment},
        )
        db.commit()
        db.refresh(dep)
        return dep

    if decision == "cancelled":
        dep.approval_status = "cancelled"
        dep.status = "cancelled"
        dep.finished_at = now
        record_audit_event(
            db,
            action="deployment.approval_cancelled",
            resource_type="deployment",
            resource_id=str(dep.id),
            organization_id=organization_id,
            actor_user_id=reviewer.id,
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(dep)
        return dep

    from app.services.devsecops_service import evaluate_security_gate

    evaluate_security_gate(
        db,
        organization_id=organization_id,
        environment_id=env.id,
        image_id=dep.image_id,
        actor=reviewer,
        ip_address=ip_address,
        raise_on_block=True,
    )
    dep.approval_status = "approved"
    dep.approved_by = reviewer.id
    dep.status = "approved"
    record_audit_event(
        db,
        action="deployment.approved",
        resource_type="deployment",
        resource_id=str(dep.id),
        organization_id=organization_id,
        actor_user_id=reviewer.id,
        ip_address=ip_address,
        metadata={"comment": payload.comment},
    )
    db.flush()
    return _execute_targets_for_deployment(db, dep=dep, env=env, actor_id=reviewer.id)


def cancel_deployment(
    db: Session,
    *,
    organization_id: uuid.UUID,
    deployment_id: uuid.UUID,
    actor: User,
    ip_address: str | None,
) -> Deployment:
    dep = (
        db.query(Deployment)
        .filter(Deployment.id == deployment_id, Deployment.organization_id == organization_id)
        .with_for_update()
        .first()
    )
    if dep is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    if dep.status not in {"pending_approval", "queued", "approved"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel deployment in status '{dep.status}'.",
        )
    dep.status = "cancelled"
    if dep.approval_status == "pending_approval":
        dep.approval_status = "cancelled"
    dep.finished_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        action="deployment.cancelled",
        resource_type="deployment",
        resource_id=str(dep.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(dep)
    return dep


def retry_deployment(
    db: Session,
    *,
    organization_id: uuid.UUID,
    deployment_id: uuid.UUID,
    actor: User,
    ip_address: str | None,
) -> Deployment:
    dep, targets = get_deployment_with_targets(
        db, organization_id=organization_id, deployment_id=deployment_id
    )
    if dep.status not in {"failed", "partially_succeeded"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only failed or partially_succeeded deployments can be retried.",
        )
    req = DeploymentCreateRequest(
        environment_id=dep.environment_id,
        image_id=dep.image_id,
        pipeline_id=dep.pipeline_id,
        target_ids=[t.target_id for t in targets],
        rollout_strategy=dep.rollout_strategy,  # type: ignore[arg-type]
    )
    return create_deployment(
        db,
        organization_id=organization_id,
        payload=req,
        actor=actor,
        ip_address=ip_address,
    )
