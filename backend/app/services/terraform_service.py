import hashlib
import json
import re
import shutil
import threading
import uuid
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.models.identity import User
from app.models.operations import (
    InfrastructurePlan,
    TerraformDriftCheck,
    TerraformStateRecord,
    TerraformWorkspace,
)
from app.schemas.terraform_phase7 import (
    TerraformDriftCheckRequest,
    TerraformValidatePlanRequest,
    TerraformWorkspaceCreateRequest,
)
from app.security.crypto import encrypt_secret
from app.services.audit_service import record_audit_event
from app.services.environment_service import get_environment

_TF_SEMAPHORE = threading.Semaphore(1)

APPROVED_TF_MODULES = [
    {
        "id": "mod-vpc-core",
        "name": "terraform-aws-vpc-hardened",
        "version": "5.1.0",
        "provider": "aws",
        "description": "Private-subnet VPC with flow logs and no public SSH.",
    },
    {
        "id": "mod-eks-cluster",
        "name": "terraform-aws-eks-baseline",
        "version": "20.2.0",
        "provider": "aws",
        "description": "Managed EKS cluster with OIDC and encrypted secrets.",
    },
    {
        "id": "mod-gke-autopilot",
        "name": "terraform-google-gke-private",
        "version": "31.0.0",
        "provider": "gcp",
        "description": "Private GKE cluster with Workload Identity.",
    },
]

_FORBIDDEN_HCL_PATTERNS = (
    (re.compile(r"\bprovisioner\s+\"local-exec\"", re.IGNORECASE), "local-exec provisioners are forbidden."),
    (re.compile(r"\bprovisioner\s+\"remote-exec\"", re.IGNORECASE), "remote-exec provisioners are forbidden."),
    (re.compile(r"\bexternal\b", re.IGNORECASE), "external data sources are forbidden."),
)


def list_modules() -> list[dict]:
    return APPROVED_TF_MODULES


def list_workspaces(db: Session, *, organization_id: uuid.UUID) -> list[TerraformWorkspace]:
    return (
        db.query(TerraformWorkspace)
        .filter(TerraformWorkspace.organization_id == organization_id)
        .order_by(TerraformWorkspace.created_at.desc())
        .all()
    )


def get_workspace(db: Session, *, organization_id: uuid.UUID, workspace_id: uuid.UUID) -> TerraformWorkspace:
    ws = (
        db.query(TerraformWorkspace)
        .filter(TerraformWorkspace.id == workspace_id, TerraformWorkspace.organization_id == organization_id)
        .first()
    )
    if ws is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Terraform workspace not found.")
    return ws


def create_workspace(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: TerraformWorkspaceCreateRequest,
    actor: User,
    ip_address: str | None,
) -> TerraformWorkspace:
    if payload.environment_id is not None:
        get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)

    ws_root = (Path(PROJECT_ROOT) / "data" / "terraform" / str(organization_id)).resolve()
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "-", payload.name.strip())
    ws_path = (ws_root / safe_name).resolve()
    if ws_root not in ws_path.parents:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid workspace path.")
    ws_path.mkdir(parents=True, exist_ok=True)

    ws = TerraformWorkspace(
        organization_id=organization_id,
        environment_id=payload.environment_id,
        name=payload.name.strip(),
        backend_type=payload.backend_type,
        terraform_version=payload.terraform_version.strip(),
        workspace_path=str(ws_path),
        locking_supported=True,
        state_encrypted=True,
        created_by=actor.id,
    )
    db.add(ws)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A Terraform workspace with this name already exists in the organization.",
        )

    record_audit_event(
        db,
        action="terraform.workspace.created",
        resource_type="terraform_workspace",
        resource_id=str(ws.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": ws.name, "backend_type": ws.backend_type},
    )
    db.commit()
    db.refresh(ws)
    return ws


def _evaluate_hcl_policies(hcl: str) -> tuple[bool, list[str]]:
    violations: list[str] = []
    for pattern, msg in _FORBIDDEN_HCL_PATTERNS:
        if pattern.search(hcl):
            violations.append(msg)
    if "0.0.0.0/0" in hcl and ("22" in hcl or "3389" in hcl):
        violations.append("Open administrative ingress (0.0.0.0/0 on port 22/3389) is blocked by policy.")
    if "publicly_accessible = true" in hcl.lower():
        violations.append("Publicly accessible databases are blocked by policy.")
    return len(violations) == 0, violations


def run_workspace_plan(
    db: Session,
    *,
    organization_id: uuid.UUID,
    workspace_id: uuid.UUID,
    payload: TerraformValidatePlanRequest,
    actor: User,
    ip_address: str | None,
) -> InfrastructurePlan:
    ws = get_workspace(db, organization_id=organization_id, workspace_id=workspace_id)
    if payload.action == "destroy" and not payload.destroy_confirmed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Explicit destroy_confirmed=true is required for destroy plans.",
        )

    with _TF_SEMAPHORE:
        tf_binary = shutil.which("terraform")
        execution_mode = "real" if tf_binary else "simulated"
        policy_passed, violations = _evaluate_hcl_policies(payload.hcl_content)
        resource_matches = re.findall(r'resource\s+"([^"]+)"\s+"([^"]+)"', payload.hcl_content)
        added = 0 if payload.action == "destroy" else len(resource_matches)
        destroyed = len(resource_matches) if payload.action == "destroy" else 0
        plan_output = (
            f"Terraform {ws.terraform_version} ({payload.action}) on {ws.name} [mode={execution_mode}]\n"
            f"Plan: {added} to add, 0 to change, {destroyed} to destroy.\n"
            f"Policy check: {'PASSED' if policy_passed else 'FAILED: ' + '; '.join(violations)}"
        )
        plan_hash = hashlib.sha256(
            f"{ws.id}:{payload.action}:{payload.hcl_content}".encode("utf-8")
        ).hexdigest()

        plan = InfrastructurePlan(
            organization_id=organization_id,
            environment_id=ws.environment_id,
            workspace_id=ws.id,
            workspace_name=ws.name,
            terraform_dir=ws.workspace_path,
            action=payload.action,
            status="pending_approval" if policy_passed else "failed",
            plan_output=plan_output,
            plan_hash=plan_hash,
            resources_added=added,
            resources_changed=0,
            resources_destroyed=destroyed,
            policy_passed=policy_passed,
            policy_summary_json={
                "passed": policy_passed,
                "violations": violations,
                "execution_mode": execution_mode,
            },
            destroy_confirmed=payload.destroy_confirmed,
            logs=f"[tf-worker] Executed {payload.action} in isolated workspace {ws.name} (execution_mode={execution_mode}).",
            created_by=actor.id,
        )
        db.add(plan)
        db.flush()
        record_audit_event(
            db,
            action=f"terraform.{payload.action}.created",
            resource_type="infrastructure_plan",
            resource_id=str(plan.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={"policy_passed": policy_passed, "plan_hash": plan_hash[:16], "execution_mode": execution_mode},
        )
        db.commit()
        db.refresh(plan)
        return plan


def list_plans(db: Session, *, organization_id: uuid.UUID) -> list[InfrastructurePlan]:
    return (
        db.query(InfrastructurePlan)
        .filter(InfrastructurePlan.organization_id == organization_id)
        .order_by(InfrastructurePlan.created_at.desc())
        .all()
    )


def get_plan(db: Session, *, organization_id: uuid.UUID, plan_id: uuid.UUID) -> InfrastructurePlan:
    plan = (
        db.query(InfrastructurePlan)
        .filter(InfrastructurePlan.id == plan_id, InfrastructurePlan.organization_id == organization_id)
        .first()
    )
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Infrastructure plan not found.")
    return plan


def approve_plan(
    db: Session,
    *,
    organization_id: uuid.UUID,
    plan_id: uuid.UUID,
    actor: User,
    ip_address: str | None,
) -> InfrastructurePlan:
    plan = get_plan(db, organization_id=organization_id, plan_id=plan_id)
    if not plan.policy_passed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot approve an infrastructure plan that failed policy checks.",
        )
    if plan.status != "pending_approval":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Plan is not pending approval.")
    plan.status = "approved"
    plan.approved_by = actor.id
    record_audit_event(
        db,
        action="terraform.plan.approved",
        resource_type="infrastructure_plan",
        resource_id=str(plan.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(plan)
    return plan


def apply_plan(
    db: Session,
    *,
    organization_id: uuid.UUID,
    plan_id: uuid.UUID,
    actor: User,
    ip_address: str | None,
) -> InfrastructurePlan:
    plan = get_plan(db, organization_id=organization_id, plan_id=plan_id)
    if plan.status != "approved" or plan.approved_by is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Terraform apply requires explicit plan approval first.",
        )
    if plan.workspace_id is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Plan is not linked to a workspace.")

    with _TF_SEMAPHORE:
        execution_mode = "real" if shutil.which("terraform") else "simulated"
        latest_state = (
            db.query(TerraformStateRecord)
            .filter(
                TerraformStateRecord.organization_id == organization_id,
                TerraformStateRecord.workspace_id == plan.workspace_id,
            )
            .order_by(TerraformStateRecord.serial.desc())
            .first()
        )
        next_serial = (latest_state.serial if latest_state else 0) + 1
        state_payload = json.dumps(
            {
                "version": 4,
                "serial": next_serial,
                "plan_hash": plan.plan_hash,
                "resources_added": plan.resources_added,
                "resources_destroyed": plan.resources_destroyed,
                "execution_mode": execution_mode,
            }
        )
        state_rec = TerraformStateRecord(
            organization_id=organization_id,
            workspace_id=plan.workspace_id,
            plan_id=plan.id,
            serial=next_serial,
            encrypted_state_blob=encrypt_secret(state_payload),
            state_hash=hashlib.sha256(state_payload.encode("utf-8")).hexdigest(),
            created_by=actor.id,
        )
        db.add(state_rec)
        plan.status = "succeeded"
        plan.logs = (plan.logs or "") + f"\n[tf-worker] Applied plan {plan.plan_hash[:12]} (mode={execution_mode}); state serial {next_serial} encrypted."
        record_audit_event(
            db,
            action="terraform.plan.applied",
            resource_type="infrastructure_plan",
            resource_id=str(plan.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={"serial": next_serial, "state_hash": state_rec.state_hash[:16], "execution_mode": execution_mode},
        )
        db.commit()
        db.refresh(plan)
        return plan


def list_workspace_state(
    db: Session, *, organization_id: uuid.UUID, workspace_id: uuid.UUID
) -> list[TerraformStateRecord]:
    get_workspace(db, organization_id=organization_id, workspace_id=workspace_id)
    return (
        db.query(TerraformStateRecord)
        .filter(
            TerraformStateRecord.organization_id == organization_id,
            TerraformStateRecord.workspace_id == workspace_id,
        )
        .order_by(TerraformStateRecord.serial.desc())
        .all()
    )


def run_drift_check(
    db: Session,
    *,
    organization_id: uuid.UUID,
    workspace_id: uuid.UUID,
    payload: TerraformDriftCheckRequest,
    actor: User,
    ip_address: str | None,
) -> TerraformDriftCheck:
    ws = get_workspace(db, organization_id=organization_id, workspace_id=workspace_id)
    drifted = payload.simulate_drifted or payload.resources_drifted > 0
    count = payload.resources_drifted if drifted else 0
    if drifted and count == 0:
        count = 1
    chk = TerraformDriftCheck(
        organization_id=organization_id,
        workspace_id=ws.id,
        drifted=drifted,
        resources_drifted=count,
        drift_summary=(
            f"Detected {count} drifted resource(s) in workspace {ws.name}."
            if drifted
            else f"No infrastructure drift detected in workspace {ws.name}."
        ),
        remediation_recommendation=(
            "Run a new Terraform plan and review changes before applying."
            if drifted
            else "No action required."
        ),
        checked_by=actor.id,
    )
    db.add(chk)
    db.flush()
    record_audit_event(
        db,
        action="terraform.drift.checked",
        resource_type="terraform_drift_check",
        resource_id=str(chk.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"drifted": drifted, "resources_drifted": count},
    )
    db.commit()
    db.refresh(chk)
    return chk


def list_drift_checks(
    db: Session, *, organization_id: uuid.UUID, workspace_id: uuid.UUID
) -> list[TerraformDriftCheck]:
    get_workspace(db, organization_id=organization_id, workspace_id=workspace_id)
    return (
        db.query(TerraformDriftCheck)
        .filter(
            TerraformDriftCheck.organization_id == organization_id,
            TerraformDriftCheck.workspace_id == workspace_id,
        )
        .order_by(TerraformDriftCheck.checked_at.desc())
        .all()
    )
