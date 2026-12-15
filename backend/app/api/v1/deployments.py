import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.middleware.rate_limit import enforce_auth_rate_limit
from app.models.deployment import Deployment
from app.schemas.deployment_phase5 import (
    ApprovalDecisionRequest,
    ApprovalResponse,
    DeploymentCreateRequest,
    DeploymentLogsResponse,
    DeploymentResponse,
    DeploymentTargetExecutionResponse,
)
from app.services import deployment_orchestration_service

router = APIRouter(tags=["deployments-and-approvals"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _to_deployment_response(db: Session, dep: Deployment) -> DeploymentResponse:
    _, targets = deployment_orchestration_service.get_deployment_with_targets(
        db, organization_id=dep.organization_id, deployment_id=dep.id
    )
    data = DeploymentResponse.model_validate(dep)
    data.target_executions = [DeploymentTargetExecutionResponse.model_validate(t) for t in targets]
    return data


@router.get("/deployments", response_model=list[DeploymentResponse])
def list_deployments(
    environment_id: uuid.UUID | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[DeploymentResponse]:
    items = deployment_orchestration_service.list_deployments(
        db, organization_id=ctx.organization.id, environment_id=environment_id
    )
    return [_to_deployment_response(db, d) for d in items]


@router.post(
    "/deployments",
    response_model=DeploymentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def create_deployment(
    payload: DeploymentCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> DeploymentResponse:
    dep = deployment_orchestration_service.create_deployment(
        db,
        organization_id=ctx.organization.id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return _to_deployment_response(db, dep)


@router.get("/deployments/{deployment_id}", response_model=DeploymentResponse)
def get_deployment(
    deployment_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> DeploymentResponse:
    dep, targets = deployment_orchestration_service.get_deployment_with_targets(
        db, organization_id=ctx.organization.id, deployment_id=deployment_id
    )
    res = DeploymentResponse.model_validate(dep)
    res.target_executions = [DeploymentTargetExecutionResponse.model_validate(t) for t in targets]
    return res


@router.get("/deployments/{deployment_id}/logs", response_model=DeploymentLogsResponse)
def get_deployment_logs(
    deployment_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> DeploymentLogsResponse:
    dep, targets = deployment_orchestration_service.get_deployment_with_targets(
        db, organization_id=ctx.organization.id, deployment_id=deployment_id
    )
    return DeploymentLogsResponse(
        deployment_id=dep.id,
        status=dep.status,
        logs=dep.deployment_logs or "",
        target_logs=[
            {
                "target_id": str(t.target_id),
                "target_name": t.target_name,
                "status": t.status,
                "logs": t.logs,
                "error_summary": t.error_summary,
            }
            for t in targets
        ],
    )


@router.post("/deployments/{deployment_id}/cancel", response_model=DeploymentResponse)
def cancel_deployment(
    deployment_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> DeploymentResponse:
    dep = deployment_orchestration_service.cancel_deployment(
        db,
        organization_id=ctx.organization.id,
        deployment_id=deployment_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return _to_deployment_response(db, dep)


@router.post("/deployments/{deployment_id}/retry", response_model=DeploymentResponse)
def retry_deployment(
    deployment_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> DeploymentResponse:
    dep = deployment_orchestration_service.retry_deployment(
        db,
        organization_id=ctx.organization.id,
        deployment_id=deployment_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return _to_deployment_response(db, dep)


@router.get("/approvals/pending", response_model=list[DeploymentResponse])
def list_pending_approvals(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[DeploymentResponse]:
    items = deployment_orchestration_service.list_pending_approvals(
        db, organization_id=ctx.organization.id
    )
    return [_to_deployment_response(db, d) for d in items]


@router.post("/deployments/{deployment_id}/approve", response_model=DeploymentResponse)
def approve_deployment(
    deployment_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> DeploymentResponse:
    dep = deployment_orchestration_service.decide_deployment_approval(
        db,
        organization_id=ctx.organization.id,
        deployment_id=deployment_id,
        decision="approved",
        payload=payload,
        reviewer=ctx.user,
        ip_address=_client_ip(request),
    )
    return _to_deployment_response(db, dep)


@router.post("/deployments/{deployment_id}/reject", response_model=DeploymentResponse)
def reject_deployment(
    deployment_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> DeploymentResponse:
    dep = deployment_orchestration_service.decide_deployment_approval(
        db,
        organization_id=ctx.organization.id,
        deployment_id=deployment_id,
        decision="rejected",
        payload=payload,
        reviewer=ctx.user,
        ip_address=_client_ip(request),
    )
    return _to_deployment_response(db, dep)


@router.post("/deployments/{deployment_id}/approval-cancel", response_model=DeploymentResponse)
def cancel_approval(
    deployment_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> DeploymentResponse:
    dep = deployment_orchestration_service.decide_deployment_approval(
        db,
        organization_id=ctx.organization.id,
        deployment_id=deployment_id,
        decision="cancelled",
        payload=payload,
        reviewer=ctx.user,
        ip_address=_client_ip(request),
    )
    return _to_deployment_response(db, dep)


@router.get("/deployments/{deployment_id}/approvals", response_model=list[ApprovalResponse])
def list_deployment_approvals(
    deployment_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[ApprovalResponse]:
    items = deployment_orchestration_service.list_deployment_approvals(
        db, organization_id=ctx.organization.id, deployment_id=deployment_id
    )
    return [ApprovalResponse.model_validate(a) for a in items]
