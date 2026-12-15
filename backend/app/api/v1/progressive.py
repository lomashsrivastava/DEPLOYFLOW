import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.progressive_phase13 import (
    ProgressiveCreateRequest,
    ProgressiveDeploymentResponse,
    ProgressiveHealthEvaluateRequest,
    ProgressiveHealthEvaluationResponse,
    ProgressivePromoteRequest,
    ProgressiveRollbackRequest,
)
from app.services import progressive_service

router = APIRouter(prefix="/progressive", tags=["progressive-delivery"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/deployments", response_model=list[ProgressiveDeploymentResponse])
def list_progressive_deployments(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[ProgressiveDeploymentResponse]:
    return progressive_service.list_progressive_deployments(db, organization_id=ctx.organization.id)


@router.post("/deployments", response_model=ProgressiveDeploymentResponse, status_code=status.HTTP_201_CREATED)
def create_progressive_deployment(
    payload: ProgressiveCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ProgressiveDeploymentResponse:
    return progressive_service.create_progressive_deployment(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.get("/deployments/{prog_id}", response_model=ProgressiveDeploymentResponse)
def get_progressive_deployment(
    prog_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> ProgressiveDeploymentResponse:
    return progressive_service.get_progressive_deployment(db, organization_id=ctx.organization.id, prog_id=prog_id)


@router.post("/deployments/{prog_id}/evaluate-health", response_model=ProgressiveHealthEvaluationResponse)
def evaluate_health(
    prog_id: uuid.UUID,
    payload: ProgressiveHealthEvaluateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ProgressiveHealthEvaluationResponse:
    return progressive_service.evaluate_health(
        db,
        organization_id=ctx.organization.id,
        prog_id=prog_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.post("/deployments/{prog_id}/promote", response_model=ProgressiveDeploymentResponse)
def promote_step(
    prog_id: uuid.UUID,
    payload: ProgressivePromoteRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ProgressiveDeploymentResponse:
    return progressive_service.promote_step(
        db,
        organization_id=ctx.organization.id,
        prog_id=prog_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.post("/deployments/{prog_id}/pause", response_model=ProgressiveDeploymentResponse)
def pause_deployment(
    prog_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ProgressiveDeploymentResponse:
    return progressive_service.pause_or_resume(
        db, organization_id=ctx.organization.id, prog_id=prog_id, pause=True, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/deployments/{prog_id}/resume", response_model=ProgressiveDeploymentResponse)
def resume_deployment(
    prog_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ProgressiveDeploymentResponse:
    return progressive_service.pause_or_resume(
        db, organization_id=ctx.organization.id, prog_id=prog_id, pause=False, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/deployments/{prog_id}/rollback", response_model=ProgressiveDeploymentResponse)
def rollback_progressive(
    prog_id: uuid.UUID,
    payload: ProgressiveRollbackRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ProgressiveDeploymentResponse:
    return progressive_service.rollback_progressive(
        db,
        organization_id=ctx.organization.id,
        prog_id=prog_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
