import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.terraform_phase7 import (
    TerraformApproveRequest,
    TerraformDriftCheckRequest,
    TerraformDriftCheckResponse,
    TerraformPlanResponse,
    TerraformStateMetaResponse,
    TerraformValidatePlanRequest,
    TerraformWorkspaceCreateRequest,
    TerraformWorkspaceResponse,
)
from app.services import terraform_service

router = APIRouter(prefix="/terraform", tags=["terraform-iac"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/modules")
def list_terraform_modules(
    ctx: OrgContext = Depends(require_org_role("viewer")),
) -> list[dict]:
    return terraform_service.list_modules()


@router.get("/workspaces", response_model=list[TerraformWorkspaceResponse])
def list_workspaces(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[TerraformWorkspaceResponse]:
    return terraform_service.list_workspaces(db, organization_id=ctx.organization.id)


@router.post("/workspaces", response_model=TerraformWorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: TerraformWorkspaceCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> TerraformWorkspaceResponse:
    return terraform_service.create_workspace(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/workspaces/{workspace_id}/plan", response_model=TerraformPlanResponse, status_code=status.HTTP_201_CREATED)
def plan_workspace(
    workspace_id: uuid.UUID,
    payload: TerraformValidatePlanRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> TerraformPlanResponse:
    return terraform_service.run_workspace_plan(
        db,
        organization_id=ctx.organization.id,
        workspace_id=workspace_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.get("/plans", response_model=list[TerraformPlanResponse])
def list_plans(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[TerraformPlanResponse]:
    return terraform_service.list_plans(db, organization_id=ctx.organization.id)


@router.get("/plans/{plan_id}", response_model=TerraformPlanResponse)
def get_plan(
    plan_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> TerraformPlanResponse:
    return terraform_service.get_plan(db, organization_id=ctx.organization.id, plan_id=plan_id)


@router.post("/plans/{plan_id}/approve", response_model=TerraformPlanResponse)
def approve_plan(
    plan_id: uuid.UUID,
    payload: TerraformApproveRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> TerraformPlanResponse:
    return terraform_service.approve_plan(
        db, organization_id=ctx.organization.id, plan_id=plan_id, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/plans/{plan_id}/apply", response_model=TerraformPlanResponse)
def apply_plan(
    plan_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> TerraformPlanResponse:
    return terraform_service.apply_plan(
        db, organization_id=ctx.organization.id, plan_id=plan_id, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.get("/workspaces/{workspace_id}/state", response_model=list[TerraformStateMetaResponse])
def list_workspace_state(
    workspace_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[TerraformStateMetaResponse]:
    return terraform_service.list_workspace_state(
        db, organization_id=ctx.organization.id, workspace_id=workspace_id
    )


@router.post("/workspaces/{workspace_id}/drift-check", response_model=TerraformDriftCheckResponse, status_code=status.HTTP_201_CREATED)
def run_drift_check(
    workspace_id: uuid.UUID,
    payload: TerraformDriftCheckRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> TerraformDriftCheckResponse:
    return terraform_service.run_drift_check(
        db,
        organization_id=ctx.organization.id,
        workspace_id=workspace_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.get("/workspaces/{workspace_id}/drift-checks", response_model=list[TerraformDriftCheckResponse])
def list_drift_checks(
    workspace_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[TerraformDriftCheckResponse]:
    return terraform_service.list_drift_checks(
        db, organization_id=ctx.organization.id, workspace_id=workspace_id
    )
