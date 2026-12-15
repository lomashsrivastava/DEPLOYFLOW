import uuid
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.deployment import DeploymentEnvironment, EnvironmentSecret
from app.models.identity import User
from app.schemas.deployment_phase5 import (
    EnvironmentCreateRequest,
    EnvironmentSecretMetaResponse,
    EnvironmentSecretUpsertRequest,
    EnvironmentUpdateRequest,
)
from app.security.crypto import decrypt_secret, encrypt_secret
from app.services.audit_service import record_audit_event


def list_environments(
    db: Session, *, organization_id: uuid.UUID, include_archived: bool = False
) -> list[DeploymentEnvironment]:
    q = db.query(DeploymentEnvironment).filter(
        DeploymentEnvironment.organization_id == organization_id
    )
    if not include_archived:
        q = q.filter(DeploymentEnvironment.is_archived.is_(False))
    return q.order_by(DeploymentEnvironment.created_at.asc()).all()


def get_environment(
    db: Session, *, organization_id: uuid.UUID, environment_id: uuid.UUID
) -> DeploymentEnvironment:
    env = (
        db.query(DeploymentEnvironment)
        .filter(
            DeploymentEnvironment.id == environment_id,
            DeploymentEnvironment.organization_id == organization_id,
        )
        .first()
    )
    if env is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Deployment environment not found."
        )
    return env


def create_environment(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: EnvironmentCreateRequest,
    actor: User,
    ip_address: str | None,
) -> DeploymentEnvironment:
    requires_approval = (
        payload.requires_approval
        if payload.requires_approval is not None
        else (payload.env_type == "production")
    )
    env = DeploymentEnvironment(
        organization_id=organization_id,
        name=payload.name.strip(),
        env_type=payload.env_type,
        url=payload.url,
        health_check_url=payload.health_check_url,
        requires_approval=requires_approval,
        allow_self_approval=payload.allow_self_approval,
        is_archived=False,
        max_concurrent_deployments=payload.max_concurrent_deployments,
        variables_json=payload.variables_json or {},
    )
    db.add(env)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An environment with this name already exists in the organization.",
        )

    record_audit_event(
        db,
        action="environment.created",
        resource_type="deployment_environment",
        resource_id=str(env.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": env.name, "env_type": env.env_type, "requires_approval": env.requires_approval},
    )
    db.commit()
    db.refresh(env)
    return env


def update_environment(
    db: Session,
    *,
    organization_id: uuid.UUID,
    environment_id: uuid.UUID,
    payload: EnvironmentUpdateRequest,
    actor: User,
    actor_role: str,
    ip_address: str | None,
) -> DeploymentEnvironment:
    env = get_environment(db, organization_id=organization_id, environment_id=environment_id)
    if env.is_archived:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Archived environments cannot be modified.",
        )
    if payload.url is not None:
        env.url = payload.url
    if payload.health_check_url is not None:
        env.health_check_url = payload.health_check_url
    if payload.requires_approval is not None:
        if env.env_type == "production" and actor_role != "owner" and not payload.requires_approval:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an organization owner can disable production approval.",
            )
        env.requires_approval = payload.requires_approval
    if payload.allow_self_approval is not None:
        env.allow_self_approval = payload.allow_self_approval
    if payload.max_concurrent_deployments is not None:
        env.max_concurrent_deployments = payload.max_concurrent_deployments
    if payload.variables_json is not None:
        env.variables_json = payload.variables_json

    record_audit_event(
        db,
        action="environment.updated",
        resource_type="deployment_environment",
        resource_id=str(env.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"requires_approval": env.requires_approval, "max_concurrent_deployments": env.max_concurrent_deployments},
    )
    db.commit()
    db.refresh(env)
    return env


def archive_environment(
    db: Session,
    *,
    organization_id: uuid.UUID,
    environment_id: uuid.UUID,
    actor: User,
    ip_address: str | None,
) -> DeploymentEnvironment:
    env = get_environment(db, organization_id=organization_id, environment_id=environment_id)
    env.is_archived = True
    record_audit_event(
        db,
        action="environment.archived",
        resource_type="deployment_environment",
        resource_id=str(env.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": env.name},
    )
    db.commit()
    db.refresh(env)
    return env


def list_environment_secrets_meta(
    db: Session, *, organization_id: uuid.UUID, environment_id: uuid.UUID
) -> list[EnvironmentSecretMetaResponse]:
    get_environment(db, organization_id=organization_id, environment_id=environment_id)
    rows = (
        db.query(EnvironmentSecret)
        .filter(
            EnvironmentSecret.organization_id == organization_id,
            EnvironmentSecret.environment_id == environment_id,
        )
        .order_by(EnvironmentSecret.key_name.asc())
        .all()
    )
    return [
        EnvironmentSecretMetaResponse(
            id=r.id,
            environment_id=r.environment_id,
            key_name=r.key_name,
            key_version=r.key_version,
            masked_preview="••••••••",
            updated_by=r.updated_by,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


def upsert_environment_secret(
    db: Session,
    *,
    organization_id: uuid.UUID,
    environment_id: uuid.UUID,
    payload: EnvironmentSecretUpsertRequest,
    actor: User,
    ip_address: str | None,
) -> EnvironmentSecretMetaResponse:
    env = get_environment(db, organization_id=organization_id, environment_id=environment_id)
    if env.is_archived:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot modify secrets on an archived environment.",
        )
    existing = (
        db.query(EnvironmentSecret)
        .filter(
            EnvironmentSecret.organization_id == organization_id,
            EnvironmentSecret.environment_id == environment_id,
            EnvironmentSecret.key_name == payload.key_name,
        )
        .first()
    )
    ciphertext = encrypt_secret(payload.secret_value)
    if existing is None:
        secret_row = EnvironmentSecret(
            organization_id=organization_id,
            environment_id=environment_id,
            key_name=payload.key_name,
            encrypted_value=ciphertext,
            key_version=1,
            updated_by=actor.id,
        )
        db.add(secret_row)
        db.flush()
    else:
        existing.encrypted_value = ciphertext
        existing.key_version += 1
        existing.updated_by = actor.id
        secret_row = existing
        db.flush()

    record_audit_event(
        db,
        action="environment.secret.upserted",
        resource_type="environment_secret",
        resource_id=str(secret_row.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"environment_id": str(environment_id), "key_name": secret_row.key_name, "key_version": secret_row.key_version},
    )
    db.commit()
    db.refresh(secret_row)
    return EnvironmentSecretMetaResponse(
        id=secret_row.id,
        environment_id=secret_row.environment_id,
        key_name=secret_row.key_name,
        key_version=secret_row.key_version,
        masked_preview="••••••••",
        updated_by=secret_row.updated_by,
        updated_at=secret_row.updated_at,
    )


def delete_environment_secret(
    db: Session,
    *,
    organization_id: uuid.UUID,
    environment_id: uuid.UUID,
    secret_id: uuid.UUID,
    actor: User,
    ip_address: str | None,
) -> None:
    get_environment(db, organization_id=organization_id, environment_id=environment_id)
    row = (
        db.query(EnvironmentSecret)
        .filter(
            EnvironmentSecret.id == secret_id,
            EnvironmentSecret.environment_id == environment_id,
            EnvironmentSecret.organization_id == organization_id,
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment secret not found.")
    key_name = row.key_name
    db.delete(row)
    record_audit_event(
        db,
        action="environment.secret.deleted",
        resource_type="environment_secret",
        resource_id=str(secret_id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"environment_id": str(environment_id), "key_name": key_name},
    )
    db.commit()


def get_decrypted_secrets_for_execution(
    db: Session, *, organization_id: uuid.UUID, environment_id: uuid.UUID
) -> dict[str, str]:
    """Internal-only helper used by deployment adapters at execution time; never expose via API."""
    rows = (
        db.query(EnvironmentSecret)
        .filter(
            EnvironmentSecret.organization_id == organization_id,
            EnvironmentSecret.environment_id == environment_id,
        )
        .all()
    )
    return {r.key_name: decrypt_secret(r.encrypted_value) for r in rows}
