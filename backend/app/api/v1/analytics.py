import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.analytics_phase17 import (
    FinOpsBudgetCreateRequest,
    FinOpsBudgetResponse,
    FinOpsCostRecordCreateRequest,
    FinOpsCostRecordResponse,
)
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["dora-and-finops"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/dora")
def get_dora_metrics(
    days: int = Query(default=30, ge=1, le=365),
    environment_id: uuid.UUID | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> dict:
    return analytics_service.compute_dora_metrics(
        db, organization_id=ctx.organization.id, days=days, environment_id=environment_id
    )


@router.get("/finops/summary")
def get_finops_summary(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> dict:
    return analytics_service.get_finops_summary(db, organization_id=ctx.organization.id)


@router.post("/finops/budgets", response_model=FinOpsBudgetResponse, status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: FinOpsBudgetCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> FinOpsBudgetResponse:
    return analytics_service.create_budget(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/finops/costs", response_model=FinOpsCostRecordResponse, status_code=status.HTTP_201_CREATED)
def record_cost(
    payload: FinOpsCostRecordCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> FinOpsCostRecordResponse:
    return analytics_service.record_cost(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )
