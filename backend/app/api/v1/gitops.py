import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.gitops_phase12 import (
    GitOpsApplicationCreateRequest,
    GitOpsApplicationResponse,
    GitOpsDriftResponse,
    GitOpsPolicyCreateRequest,
    GitOpsPolicyResponse,
    GitOpsReconcileRequest,
    GitOpsReconciliationResponse,
    GitOpsSyncRequest,
    GitOpsSyncResponse,
)
from app.services import gitops_service

router = APIRouter(prefix="/gitops", tags=["gitops-and-reconciliation"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/policies", response_model=list[GitOpsPolicyResponse])
def list_policies(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[GitOpsPolicyResponse]:
    return gitops_service.list_policies(db, organization_id=ctx.organization.id)


@router.post("/policies", response_model=GitOpsPolicyResponse, status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: GitOpsPolicyCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> GitOpsPolicyResponse:
    return gitops_service.create_policy(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.get("/applications", response_model=list[GitOpsApplicationResponse])
def list_applications(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[GitOpsApplicationResponse]:
    return gitops_service.list_applications(db, organization_id=ctx.organization.id)


@router.post("/applications", response_model=GitOpsApplicationResponse, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: GitOpsApplicationCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> GitOpsApplicationResponse:
    return gitops_service.create_application(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.get("/applications/{app_id}", response_model=GitOpsApplicationResponse)
def get_application(
    app_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> GitOpsApplicationResponse:
    return gitops_service.get_application(db, organization_id=ctx.organization.id, app_id=app_id)


@router.post("/applications/{app_id}/sync", response_model=GitOpsSyncResponse, status_code=status.HTTP_201_CREATED)
def sync_application(
    app_id: uuid.UUID,
    payload: GitOpsSyncRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> GitOpsSyncResponse:
    return gitops_service.sync_and_detect_drift(
        db,
        organization_id=ctx.organization.id,
        app_id=app_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.get("/applications/{app_id}/syncs", response_model=list[GitOpsSyncResponse])
def list_syncs(
    app_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[GitOpsSyncResponse]:
    return gitops_service.list_syncs(db, organization_id=ctx.organization.id, app_id=app_id)


@router.get("/applications/{app_id}/drift", response_model=list[GitOpsDriftResponse])
def list_drift(
    app_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[GitOpsDriftResponse]:
    return gitops_service.list_drift_records(db, organization_id=ctx.organization.id, app_id=app_id)


@router.post("/applications/{app_id}/reconcile", response_model=GitOpsReconciliationResponse)
def reconcile_application(
    app_id: uuid.UUID,
    payload: GitOpsReconcileRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> GitOpsReconciliationResponse:
    return gitops_service.reconcile_application(
        db,
        organization_id=ctx.organization.id,
        app_id=app_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.post("/reconciliations/{rec_id}/cancel", response_model=GitOpsReconciliationResponse)
def cancel_reconciliation(
    rec_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> GitOpsReconciliationResponse:
    return gitops_service.cancel_reconciliation(
        db, organization_id=ctx.organization.id, rec_id=rec_id, actor=ctx.user, ip_address=_client_ip(request)
    )
