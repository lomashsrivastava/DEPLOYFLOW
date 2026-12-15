import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.deployment_phase5 import (
    EnvironmentCreateRequest,
    EnvironmentResponse,
    EnvironmentSecretMetaResponse,
    EnvironmentSecretUpsertRequest,
    EnvironmentUpdateRequest,
    TargetCreateRequest,
    TargetResponse,
    TargetUpdateRequest,
)
from app.services import environment_service, target_adapter_service

router = APIRouter(tags=["environments-and-targets"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/environments", response_model=list[EnvironmentResponse])
def list_environments(
    include_archived: bool = Query(default=False),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[EnvironmentResponse]:
    items = environment_service.list_environments(
        db, organization_id=ctx.organization.id, include_archived=include_archived
    )
    return [EnvironmentResponse.model_validate(e) for e in items]


@router.post("/environments", response_model=EnvironmentResponse, status_code=status.HTTP_201_CREATED)
def create_environment(
    payload: EnvironmentCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> EnvironmentResponse:
    env = environment_service.create_environment(
        db,
        organization_id=ctx.organization.id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return EnvironmentResponse.model_validate(env)


@router.get("/environments/{env_id}", response_model=EnvironmentResponse)
def get_environment(
    env_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> EnvironmentResponse:
    env = environment_service.get_environment(
        db, organization_id=ctx.organization.id, environment_id=env_id
    )
    return EnvironmentResponse.model_validate(env)


@router.patch("/environments/{env_id}", response_model=EnvironmentResponse)
def update_environment(
    env_id: uuid.UUID,
    payload: EnvironmentUpdateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> EnvironmentResponse:
    env = environment_service.update_environment(
        db,
        organization_id=ctx.organization.id,
        environment_id=env_id,
        payload=payload,
        actor=ctx.user,
        actor_role=ctx.role,
        ip_address=_client_ip(request),
    )
    return EnvironmentResponse.model_validate(env)


@router.post("/environments/{env_id}/archive", response_model=EnvironmentResponse)
def archive_environment(
    env_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> EnvironmentResponse:
    env = environment_service.archive_environment(
        db,
        organization_id=ctx.organization.id,
        environment_id=env_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return EnvironmentResponse.model_validate(env)


@router.get("/environments/{env_id}/secrets", response_model=list[EnvironmentSecretMetaResponse])
def list_environment_secrets(
    env_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[EnvironmentSecretMetaResponse]:
    return environment_service.list_environment_secrets_meta(
        db, organization_id=ctx.organization.id, environment_id=env_id
    )


@router.put("/environments/{env_id}/secrets", response_model=EnvironmentSecretMetaResponse)
def upsert_environment_secret(
    env_id: uuid.UUID,
    payload: EnvironmentSecretUpsertRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> EnvironmentSecretMetaResponse:
    return environment_service.upsert_environment_secret(
        db,
        organization_id=ctx.organization.id,
        environment_id=env_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.delete(
    "/environments/{env_id}/secrets/{secret_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_environment_secret(
    env_id: uuid.UUID,
    secret_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> None:
    environment_service.delete_environment_secret(
        db,
        organization_id=ctx.organization.id,
        environment_id=env_id,
        secret_id=secret_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.get("/targets", response_model=list[TargetResponse])
def list_targets(
    environment_id: uuid.UUID | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[TargetResponse]:
    items = target_adapter_service.list_targets(
        db, organization_id=ctx.organization.id, environment_id=environment_id
    )
    return [TargetResponse.model_validate(t) for t in items]


@router.post("/targets", response_model=TargetResponse, status_code=status.HTTP_201_CREATED)
def create_target(
    payload: TargetCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> TargetResponse:
    t = target_adapter_service.create_target(
        db,
        organization_id=ctx.organization.id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return TargetResponse.model_validate(t)


@router.get("/targets/{target_id}", response_model=TargetResponse)
def get_target(
    target_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> TargetResponse:
    t = target_adapter_service.get_target(
        db, organization_id=ctx.organization.id, target_id=target_id
    )
    return TargetResponse.model_validate(t)


@router.patch("/targets/{target_id}", response_model=TargetResponse)
def update_target(
    target_id: uuid.UUID,
    payload: TargetUpdateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> TargetResponse:
    t = target_adapter_service.update_target(
        db,
        organization_id=ctx.organization.id,
        target_id=target_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return TargetResponse.model_validate(t)


@router.post("/targets/{target_id}/validate", response_model=TargetResponse)
def validate_target(
    target_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> TargetResponse:
    t = target_adapter_service.validate_target(
        db,
        organization_id=ctx.organization.id,
        target_id=target_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return TargetResponse.model_validate(t)


@router.delete("/targets/{target_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_target(
    target_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> None:
    target_adapter_service.delete_target(
        db,
        organization_id=ctx.organization.id,
        target_id=target_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
