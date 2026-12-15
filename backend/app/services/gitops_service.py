import re
import uuid
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any

import yaml
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.models.gitops import (
    GitOpsApplication,
    GitOpsDriftRecord,
    GitOpsEnvironmentBinding,
    GitOpsPolicy,
    GitOpsReconciliation,
    GitOpsRepositorySource,
    GitOpsResourceState,
    GitOpsSync,
)
from app.models.github import Repository
from app.models.identity import User
from app.schemas.gitops_phase12 import (
    GitOpsApplicationCreateRequest,
    GitOpsPolicyCreateRequest,
    GitOpsReconcileRequest,
    GitOpsSyncRequest,
)
from app.services.audit_service import record_audit_event
from app.services.deployment_orchestration_service import _validate_immutable_image
from app.services.environment_service import get_environment


def _validate_gitops_path(raw_path: str) -> str:
    cleaned = raw_path.strip().replace("\\", "/")
    if not cleaned or cleaned.startswith("/") or ".." in PurePosixPath(cleaned).parts:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid GitOps repository path: must be relative without '..' traversal.",
        )
    if re.search(r"[\x00-\x1f]", cleaned):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid control characters in path.")
    return cleaned


def create_policy(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: GitOpsPolicyCreateRequest,
    actor: User,
    ip_address: str | None,
) -> GitOpsPolicy:
    pol = GitOpsPolicy(
        organization_id=organization_id,
        name=payload.name.strip(),
        reconciliation_mode=payload.reconciliation_mode,
        require_approval=payload.require_approval,
        block_on_security_gate=payload.block_on_security_gate,
    )
    db.add(pol)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="GitOps policy name already exists.")
    record_audit_event(
        db,
        action="gitops.policy.created",
        resource_type="gitops_policy",
        resource_id=str(pol.id),
        organization_id=organization_id,
        actor_user_id=actor.id if actor else None,
        ip_address=ip_address,
        metadata={"mode": pol.reconciliation_mode},
    )
    db.commit()
    db.refresh(pol)
    return pol


def list_policies(db: Session, *, organization_id: uuid.UUID) -> list[GitOpsPolicy]:
    return (
        db.query(GitOpsPolicy)
        .filter(GitOpsPolicy.organization_id == organization_id)
        .order_by(GitOpsPolicy.created_at.desc())
        .all()
    )


def create_application(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: GitOpsApplicationCreateRequest,
    actor: User,
    ip_address: str | None,
) -> GitOpsApplication:
    repo = (
        db.query(Repository)
        .filter(Repository.id == payload.repository_id, Repository.organization_id == organization_id)
        .first()
    )
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found.")

    env = get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)
    pol = (
        db.query(GitOpsPolicy)
        .filter(GitOpsPolicy.id == payload.policy_id, GitOpsPolicy.organization_id == organization_id)
        .first()
    )
    if pol is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="GitOps policy not found.")

    img_digest: str | None = None
    if payload.desired_image_id is not None:
        img = _validate_immutable_image(db, organization_id=organization_id, image_id=payload.desired_image_id)
        img_digest = img.digest

    safe_path = _validate_gitops_path(payload.path)
    src = GitOpsRepositorySource(
        organization_id=organization_id,
        repository_id=repo.id,
        branch=payload.branch.strip(),
        path=safe_path,
        is_enabled=True,
    )
    binding = GitOpsEnvironmentBinding(
        organization_id=organization_id,
        environment_id=env.id,
        cluster_id=payload.cluster_id,
        namespace=payload.namespace.strip(),
    )
    db.add(src)
    db.add(binding)
    db.flush()

    app_row = GitOpsApplication(
        organization_id=organization_id,
        name=payload.name.strip(),
        source_id=src.id,
        binding_id=binding.id,
        policy_id=pol.id,
        desired_image_id=payload.desired_image_id,
        desired_image_digest=img_digest,
        desired_replicas=payload.desired_replicas,
        sync_status="out_of_sync",
        drift_status="unknown",
        created_by=actor.id,
    )
    db.add(app_row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="GitOps application name already exists.")

    record_audit_event(
        db,
        action="gitops.application.created",
        resource_type="gitops_application",
        resource_id=str(app_row.id),
        organization_id=organization_id,
        actor_user_id=actor.id if actor else None,
        ip_address=ip_address,
        metadata={"name": app_row.name, "path": safe_path},
    )
    db.commit()
    db.refresh(app_row)
    return app_row


def list_applications(db: Session, *, organization_id: uuid.UUID) -> list[GitOpsApplication]:
    return (
        db.query(GitOpsApplication)
        .filter(GitOpsApplication.organization_id == organization_id)
        .order_by(GitOpsApplication.created_at.desc())
        .all()
    )


def get_application(db: Session, *, organization_id: uuid.UUID, app_id: uuid.UUID) -> GitOpsApplication:
    app_row = (
        db.query(GitOpsApplication)
        .filter(GitOpsApplication.id == app_id, GitOpsApplication.organization_id == organization_id)
        .first()
    )
    if app_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="GitOps application not found.")
    return app_row


def sync_and_detect_drift(
    db: Session,
    *,
    organization_id: uuid.UUID,
    app_id: uuid.UUID,
    payload: GitOpsSyncRequest,
    actor: User | None,
    ip_address: str | None,
) -> GitOpsSync:
    app_row = get_application(db, organization_id=organization_id, app_id=app_id)
    if payload.idempotency_key:
        existing_sync = (
            db.query(GitOpsSync)
            .filter(
                GitOpsSync.organization_id == organization_id,
                GitOpsSync.application_id == app_row.id,
                GitOpsSync.idempotency_key == payload.idempotency_key,
            )
            .first()
        )
        if existing_sync is not None:
            return existing_sync

    try:
        docs = [d for d in yaml.safe_load_all(payload.desired_manifest_yaml) if isinstance(d, dict)]
    except yaml.YAMLError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid desired-state YAML: {exc}",
        ) from exc
    if not docs:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="No valid resources in YAML.")

    # Clear old open drift records for re-evaluation
    db.query(GitOpsDriftRecord).filter(
        GitOpsDriftRecord.organization_id == organization_id,
        GitOpsDriftRecord.application_id == app_row.id,
        GitOpsDriftRecord.resolution_status == "open",
    ).update({"resolution_status": "ignored"})
    db.query(GitOpsResourceState).filter(
        GitOpsResourceState.organization_id == organization_id,
        GitOpsResourceState.application_id == app_row.id,
    ).delete()

    observed_map: dict[str, dict[str, Any]] = {}
    for obs in payload.observed_resources or []:
        key = f"{obs.get('kind', 'Deployment')}/{obs.get('name', 'unknown')}"
        observed_map[key] = obs

    drifts_found = 0
    seen_keys: set[str] = set()
    for doc in docs:
        kind = str(doc.get("kind", "Deployment"))
        meta = doc.get("metadata") or {}
        name = str(meta.get("name", "app"))
        ns = str(meta.get("namespace", "default"))
        key = f"{kind}/{name}"
        seen_keys.add(key)

        spec = doc.get("spec") or {}
        desired_replicas = int(spec.get("replicas", app_row.desired_replicas))
        desired_digest = str(spec.get("image_digest") or app_row.desired_image_digest or "")
        obs = observed_map.get(key)

        db.add(
            GitOpsResourceState(
                organization_id=organization_id,
                application_id=app_row.id,
                resource_kind=kind,
                resource_name=name,
                namespace=ns,
                desired_json={"replicas": desired_replicas, "image_digest": desired_digest},
                observed_json=obs,
                image_digest=desired_digest or None,
                replicas_desired=desired_replicas,
                replicas_observed=int(obs.get("replicas", 0)) if obs else 0,
            )
        )

        if obs is None:
            drifts_found += 1
            db.add(
                GitOpsDriftRecord(
                    organization_id=organization_id,
                    application_id=app_row.id,
                    resource_identity=key,
                    drift_type="missing",
                    desired_value=redact_secrets(f"replicas={desired_replicas}, digest={desired_digest}"),
                    observed_value="missing",
                    difference_summary=f"Resource {key} declared in Git revision {payload.commit_sha[:8]} is missing.",
                    severity="high",
                )
            )
        else:
            obs_rep = int(obs.get("replicas", 0))
            obs_dig = str(obs.get("image_digest", ""))
            if obs_rep != desired_replicas:
                drifts_found += 1
                db.add(
                    GitOpsDriftRecord(
                        organization_id=organization_id,
                        application_id=app_row.id,
                        resource_identity=key,
                        drift_type="replicas",
                        desired_value=str(desired_replicas),
                        observed_value=str(obs_rep),
                        difference_summary=f"Replica drift on {key}: desired {desired_replicas}, observed {obs_rep}.",
                        severity="medium",
                    )
                )
            if desired_digest and obs_dig != desired_digest:
                drifts_found += 1
                db.add(
                    GitOpsDriftRecord(
                        organization_id=organization_id,
                        application_id=app_row.id,
                        resource_identity=key,
                        drift_type="image_digest",
                        desired_value=desired_digest,
                        observed_value=obs_dig or "none",
                        difference_summary=f"Image digest drift on {key}.",
                        severity="high",
                    )
                )

    for obs_key, obs in observed_map.items():
        if obs_key not in seen_keys:
            drifts_found += 1
            db.add(
                GitOpsDriftRecord(
                    organization_id=organization_id,
                    application_id=app_row.id,
                    resource_identity=obs_key,
                    drift_type="unexpected",
                    desired_value="absent",
                    observed_value=redact_secrets(str(obs)),
                    difference_summary=f"Unexpected live resource {obs_key} not declared in Git.",
                    severity="medium",
                )
            )

    app_row.desired_revision = payload.commit_sha
    app_row.drift_status = "drifted" if drifts_found > 0 else "clean"
    app_row.sync_status = "out_of_sync" if drifts_found > 0 else "synced"
    app_row.last_synced_at = datetime.now(timezone.utc)

    sync_row = GitOpsSync(
        organization_id=organization_id,
        application_id=app_row.id,
        commit_sha=payload.commit_sha,
        status="succeeded",
        trigger_type=payload.trigger_type,
        idempotency_key=payload.idempotency_key,
        summary=f"Synced revision {payload.commit_sha[:8]}; detected {drifts_found} drift(s).",
    )
    db.add(sync_row)
    db.flush()

    record_audit_event(
        db,
        action="gitops.sync.completed",
        resource_type="gitops_sync",
        resource_id=str(sync_row.id),
        organization_id=organization_id,
        actor_user_id=actor.id if actor else None,
        ip_address=ip_address,
        metadata={"commit_sha": payload.commit_sha, "drifts_found": drifts_found},
    )
    db.commit()
    db.refresh(sync_row)
    return sync_row


def list_drift_records(
    db: Session, *, organization_id: uuid.UUID, app_id: uuid.UUID
) -> list[GitOpsDriftRecord]:
    get_application(db, organization_id=organization_id, app_id=app_id)
    return (
        db.query(GitOpsDriftRecord)
        .filter(GitOpsDriftRecord.organization_id == organization_id, GitOpsDriftRecord.application_id == app_id)
        .order_by(GitOpsDriftRecord.detected_at.desc())
        .all()
    )


def list_syncs(db: Session, *, organization_id: uuid.UUID, app_id: uuid.UUID) -> list[GitOpsSync]:
    get_application(db, organization_id=organization_id, app_id=app_id)
    return (
        db.query(GitOpsSync)
        .filter(GitOpsSync.organization_id == organization_id, GitOpsSync.application_id == app_id)
        .order_by(GitOpsSync.created_at.desc())
        .all()
    )


def reconcile_application(
    db: Session,
    *,
    organization_id: uuid.UUID,
    app_id: uuid.UUID,
    payload: GitOpsReconcileRequest,
    actor: User,
    ip_address: str | None,
) -> GitOpsReconciliation:
    app_row = get_application(db, organization_id=organization_id, app_id=app_id)
    if payload.idempotency_key:
        existing = (
            db.query(GitOpsReconciliation)
            .filter(
                GitOpsReconciliation.organization_id == organization_id,
                GitOpsReconciliation.application_id == app_row.id,
                GitOpsReconciliation.idempotency_key == payload.idempotency_key,
            )
            .first()
        )
        if existing is not None:
            return existing

    pol = db.query(GitOpsPolicy).filter(GitOpsPolicy.id == app_row.policy_id).first()
    binding = db.query(GitOpsEnvironmentBinding).filter(GitOpsEnvironmentBinding.id == app_row.binding_id).first()
    open_drifts = (
        db.query(GitOpsDriftRecord)
        .filter(
            GitOpsDriftRecord.organization_id == organization_id,
            GitOpsDriftRecord.application_id == app_row.id,
            GitOpsDriftRecord.resolution_status == "open",
        )
        .all()
    )
    preview = {
        "desired_revision": app_row.desired_revision,
        "open_drifts": [d.resource_identity for d in open_drifts],
        "policy_mode": pol.reconciliation_mode if pol else "manual",
    }

    if payload.preview_only or (pol and pol.reconciliation_mode == "report_only"):
        rec = GitOpsReconciliation(
            organization_id=organization_id,
            application_id=app_row.id,
            policy_mode=pol.reconciliation_mode if pol else "manual",
            preview_json=preview,
            status="preview",
            idempotency_key=payload.idempotency_key,
            execution_mode="simulated",
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    if pol and pol.block_on_security_gate and app_row.desired_image_id is not None:
        from app.services.devsecops_service import evaluate_security_gate

        gate = evaluate_security_gate(
            db,
            organization_id=organization_id,
            environment_id=binding.environment_id if binding else None,
            image_id=app_row.desired_image_id,
            actor=actor,
            ip_address=ip_address,
            raise_on_block=False,
        )
        if not gate["passed"]:
            rec = GitOpsReconciliation(
                organization_id=organization_id,
                application_id=app_row.id,
                policy_mode=pol.reconciliation_mode,
                preview_json=preview,
                status="blocked",
                idempotency_key=payload.idempotency_key,
                execution_mode="simulated",
                error_summary="; ".join(gate["reasons"]),
            )
            db.add(rec)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"GitOps reconciliation blocked by security gate: {rec.error_summary}",
            )

    if pol and pol.reconciliation_mode == "manual" and pol.require_approval and not payload.approve:
        rec = GitOpsReconciliation(
            organization_id=organization_id,
            application_id=app_row.id,
            policy_mode=pol.reconciliation_mode,
            preview_json=preview,
            status="pending_approval",
            idempotency_key=payload.idempotency_key,
            execution_mode="simulated",
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    for d in open_drifts:
        d.resolution_status = "reconciled"
    app_row.observed_revision = app_row.desired_revision
    app_row.drift_status = "clean"
    app_row.sync_status = "synced"

    rec = GitOpsReconciliation(
        organization_id=organization_id,
        application_id=app_row.id,
        policy_mode=pol.reconciliation_mode if pol else "manual",
        preview_json=preview,
        status="succeeded",
        approved_by=actor.id,
        idempotency_key=payload.idempotency_key,
        execution_mode="simulated",
    )
    db.add(rec)
    db.flush()
    record_audit_event(
        db,
        action="gitops.reconciliation.succeeded",
        resource_type="gitops_reconciliation",
        resource_id=str(rec.id),
        organization_id=organization_id,
        actor_user_id=actor.id if actor else None,
        ip_address=ip_address,
        metadata={"application_id": str(app_row.id), "revision": app_row.desired_revision},
    )
    db.commit()
    db.refresh(rec)
    return rec


def cancel_reconciliation(
    db: Session, *, organization_id: uuid.UUID, rec_id: uuid.UUID, actor: User, ip_address: str | None
) -> GitOpsReconciliation:
    rec = (
        db.query(GitOpsReconciliation)
        .filter(GitOpsReconciliation.id == rec_id, GitOpsReconciliation.organization_id == organization_id)
        .first()
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reconciliation not found.")
    if rec.status in {"succeeded", "cancelled"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot cancel completed reconciliation.")
    rec.status = "cancelled"
    record_audit_event(
        db,
        action="gitops.reconciliation.cancelled",
        resource_type="gitops_reconciliation",
        resource_id=str(rec.id),
        organization_id=organization_id,
        actor_user_id=actor.id if actor else None,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rec)
    return rec
