import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.release_phase6 import (
    HealthCheckConfigCreateRequest,
    HealthCheckConfigResponse,
    HealthCheckExecuteRequest,
    HealthCheckResultResponse,
    ReleaseCreateRequest,
    ReleasePromoteRequest,
    ReleasePromotionResponse,
    ReleaseResponse,
    ReleaseUpdateRequest,
    RollbackCreateRequest,
    RollbackResponse,
)
from app.services import health_check_service, release_service, rollback_service

router = APIRouter(tags=["releases-health-rollback"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/releases", response_model=list[ReleaseResponse])
def list_releases(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[ReleaseResponse]:
    return release_service.list_releases(db, organization_id=ctx.organization.id)


@router.post("/releases", response_model=ReleaseResponse, status_code=status.HTTP_201_CREATED)
def create_release(
    payload: ReleaseCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ReleaseResponse:
    return release_service.create_release(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.get("/releases/compare")
def compare_releases(
    base_release_id: uuid.UUID = Query(...),
    target_release_id: uuid.UUID = Query(...),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> dict:
    return release_service.compare_releases(
        db,
        organization_id=ctx.organization.id,
        base_release_id=base_release_id,
        target_release_id=target_release_id,
    )


@router.get("/releases/{release_id}", response_model=ReleaseResponse)
def get_release(
    release_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> ReleaseResponse:
    return release_service.get_release(db, organization_id=ctx.organization.id, release_id=release_id)


@router.patch("/releases/{release_id}", response_model=ReleaseResponse)
def update_release(
    release_id: uuid.UUID,
    payload: ReleaseUpdateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ReleaseResponse:
    return release_service.update_release(
        db,
        organization_id=ctx.organization.id,
        release_id=release_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.post("/releases/{release_id}/ready", response_model=ReleaseResponse)
def mark_release_ready(
    release_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ReleaseResponse:
    return release_service.mark_release_ready(
        db, organization_id=ctx.organization.id, release_id=release_id, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/releases/{release_id}/archive", response_model=ReleaseResponse)
def archive_release(
    release_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> ReleaseResponse:
    return release_service.archive_release(
        db, organization_id=ctx.organization.id, release_id=release_id, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/releases/{release_id}/promote", response_model=ReleasePromotionResponse)
def promote_release(
    release_id: uuid.UUID,
    payload: ReleasePromoteRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ReleasePromotionResponse:
    return release_service.promote_release(
        db,
        organization_id=ctx.organization.id,
        release_id=release_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.get("/releases/{release_id}/promotions", response_model=list[ReleasePromotionResponse])
def list_release_promotions(
    release_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[ReleasePromotionResponse]:
    return release_service.list_release_promotions(
        db, organization_id=ctx.organization.id, release_id=release_id
    )


@router.get("/health-checks/configs", response_model=list[HealthCheckConfigResponse])
def list_health_check_configs(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[HealthCheckConfigResponse]:
    return health_check_service.list_health_check_configs(db, organization_id=ctx.organization.id)


@router.post("/health-checks/configs", response_model=HealthCheckConfigResponse, status_code=status.HTTP_201_CREATED)
def create_health_check_config(
    payload: HealthCheckConfigCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> HealthCheckConfigResponse:
    return health_check_service.create_health_check_config(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/health-checks/configs/{config_id}/execute", response_model=HealthCheckResultResponse)
def execute_health_check(
    config_id: uuid.UUID,
    payload: HealthCheckExecuteRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> HealthCheckResultResponse:
    return health_check_service.execute_health_check(
        db,
        organization_id=ctx.organization.id,
        config_id=config_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.get("/health-checks/results", response_model=list[HealthCheckResultResponse])
def list_health_check_results(
    config_id: uuid.UUID | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[HealthCheckResultResponse]:
    return health_check_service.list_health_check_results(
        db, organization_id=ctx.organization.id, config_id=config_id
    )


@router.get("/rollbacks", response_model=list[RollbackResponse])
def list_rollbacks(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[RollbackResponse]:
    return rollback_service.list_rollbacks(db, organization_id=ctx.organization.id)


@router.post("/rollbacks", response_model=RollbackResponse, status_code=status.HTTP_201_CREATED)
def create_manual_rollback(
    payload: RollbackCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> RollbackResponse:
    return rollback_service.create_manual_rollback(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )
