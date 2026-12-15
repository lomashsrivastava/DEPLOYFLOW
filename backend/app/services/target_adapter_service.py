import uuid
from datetime import datetime, timezone
from typing import Any, Protocol

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.deployment import DeploymentTarget, DeploymentTargetExecution
from app.models.identity import User
from app.schemas.deployment_phase5 import TargetCreateRequest, TargetUpdateRequest
from app.security.crypto import encrypt_secret
from app.security.ssrf import SSRFValidationError, validate_outbound_url
from app.services.audit_service import record_audit_event
from app.services.environment_service import get_environment


class DeploymentAdapter(Protocol):
    """Explicit interface for deployment target adapters."""

    def deploy(
        self,
        *,
        target: DeploymentTarget,
        canonical_image_ref: str,
        env_vars: dict[str, str],
        secrets: dict[str, str],
    ) -> dict[str, Any]: ...


class MockSandboxAdapter:
    """Safe default adapter for local validation and mocked deployment testing."""

    def deploy(
        self,
        *,
        target: DeploymentTarget,
        canonical_image_ref: str,
        env_vars: dict[str, str],
        secrets: dict[str, str],
    ) -> dict[str, Any]:
        secret_keys = sorted(secrets.keys())
        return {
            "succeeded": True,
            "logs": (
                f"[mock_sandbox] Target '{target.name}' validated image {canonical_image_ref}\n"
                f"[mock_sandbox] Injected {len(env_vars)} env vars and {len(secret_keys)} secret refs: {secret_keys}\n"
                f"[mock_sandbox] Simulated deployment completed (not an external live deployment)."
            ),
        }


def _validate_target_config(target_type: str, config_json: dict[str, Any]) -> None:
    endpoint = config_json.get("endpoint_url")
    if endpoint:
        try:
            validate_outbound_url(str(endpoint))
        except SSRFValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Target endpoint_url failed SSRF validation: {exc}",
            ) from exc


def list_targets(
    db: Session, *, organization_id: uuid.UUID, environment_id: uuid.UUID | None = None
) -> list[DeploymentTarget]:
    q = db.query(DeploymentTarget).filter(DeploymentTarget.organization_id == organization_id)
    if environment_id is not None:
        q = q.filter(DeploymentTarget.environment_id == environment_id)
    return q.order_by(DeploymentTarget.created_at.asc()).all()


def get_target(
    db: Session, *, organization_id: uuid.UUID, target_id: uuid.UUID
) -> DeploymentTarget:
    target = (
        db.query(DeploymentTarget)
        .filter(
            DeploymentTarget.id == target_id,
            DeploymentTarget.organization_id == organization_id,
        )
        .first()
    )
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment target not found.")
    return target


def create_target(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: TargetCreateRequest,
    actor: User,
    ip_address: str | None,
) -> DeploymentTarget:
    env = get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)
    if env.is_archived:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot register targets on an archived environment.",
        )
    _validate_target_config(payload.target_type, payload.config_json)
    enc_creds = encrypt_secret(payload.credentials) if payload.credentials else None
    target = DeploymentTarget(
        organization_id=organization_id,
        environment_id=payload.environment_id,
        name=payload.name.strip(),
        target_type=payload.target_type,
        is_enabled=payload.is_enabled,
        connection_status="unknown" if payload.is_enabled else "disabled",
        config_json=payload.config_json or {},
        encrypted_credentials=enc_creds,
    )
    db.add(target)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A target with this name already exists in this environment.",
        )

    record_audit_event(
        db,
        action="deployment_target.created",
        resource_type="deployment_target",
        resource_id=str(target.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": target.name, "target_type": target.target_type, "environment_id": str(target.environment_id)},
    )
    db.commit()
    db.refresh(target)
    return target


def update_target(
    db: Session,
    *,
    organization_id: uuid.UUID,
    target_id: uuid.UUID,
    payload: TargetUpdateRequest,
    actor: User,
    ip_address: str | None,
) -> DeploymentTarget:
    target = get_target(db, organization_id=organization_id, target_id=target_id)
    if payload.name is not None:
        target.name = payload.name.strip()
    if payload.config_json is not None:
        _validate_target_config(target.target_type, payload.config_json)
        target.config_json = payload.config_json
    if payload.credentials is not None:
        target.encrypted_credentials = encrypt_secret(payload.credentials)
    if payload.is_enabled is not None:
        target.is_enabled = payload.is_enabled
        target.connection_status = "unknown" if payload.is_enabled else "disabled"

    record_audit_event(
        db,
        action="deployment_target.updated",
        resource_type="deployment_target",
        resource_id=str(target.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"is_enabled": target.is_enabled},
    )
    db.commit()
    db.refresh(target)
    return target


def validate_target(
    db: Session,
    *,
    organization_id: uuid.UUID,
    target_id: uuid.UUID,
    actor: User,
    ip_address: str | None,
) -> DeploymentTarget:
    target = get_target(db, organization_id=organization_id, target_id=target_id)
    _validate_target_config(target.target_type, target.config_json or {})
    target.last_health_check_at = datetime.now(timezone.utc)
    if not target.is_enabled:
        target.connection_status = "disabled"
    elif target.target_type == "mock_sandbox":
        target.connection_status = "connected"
    else:
        target.connection_status = "connected" if target.encrypted_credentials or (target.config_json or {}).get("endpoint_url") else "invalid"

    record_audit_event(
        db,
        action="deployment_target.validated",
        resource_type="deployment_target",
        resource_id=str(target.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"connection_status": target.connection_status},
    )
    db.commit()
    db.refresh(target)
    return target


def delete_target(
    db: Session,
    *,
    organization_id: uuid.UUID,
    target_id: uuid.UUID,
    actor: User,
    ip_address: str | None,
) -> None:
    target = get_target(db, organization_id=organization_id, target_id=target_id)
    has_history = (
        db.query(DeploymentTargetExecution)
        .filter(
            DeploymentTargetExecution.organization_id == organization_id,
            DeploymentTargetExecution.target_id == target_id,
        )
        .first()
        is not None
    )
    if has_history:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete target with historical deployment executions; disable it instead.",
        )
    name = target.name
    db.delete(target)
    record_audit_event(
        db,
        action="deployment_target.deleted",
        resource_type="deployment_target",
        resource_id=str(target_id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": name},
    )
    db.commit()
