import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.preview_phase15 import (
    PreviewCreateRequest,
    PreviewEnvironmentResponse,
    PreviewWebhookEventRequest,
)
from app.services import preview_service

router = APIRouter(prefix="/previews", tags=["ephemeral-previews"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("", response_model=list[PreviewEnvironmentResponse])
def list_previews(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[PreviewEnvironmentResponse]:
    return preview_service.list_previews(db, organization_id=ctx.organization.id)


@router.post("", response_model=PreviewEnvironmentResponse, status_code=status.HTTP_201_CREATED)
def create_preview(
    payload: PreviewCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> PreviewEnvironmentResponse:
    return preview_service.create_or_update_preview(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/webhook-event", response_model=PreviewEnvironmentResponse | None)
def process_pr_event(
    payload: PreviewWebhookEventRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> PreviewEnvironmentResponse | None:
    return preview_service.handle_pr_webhook_event(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/cleanup-expired", response_model=list[PreviewEnvironmentResponse])
def cleanup_expired_previews(
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> list[PreviewEnvironmentResponse]:
    return preview_service.cleanup_expired_previews(
        db, organization_id=ctx.organization.id, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/{preview_id}/cleanup", response_model=PreviewEnvironmentResponse)
def cleanup_preview(
    preview_id: uuid.UUID,
    request: Request,
    simulate_failure: bool = Query(default=False),
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> PreviewEnvironmentResponse:
    return preview_service.cleanup_preview(
        db,
        organization_id=ctx.organization.id,
        preview_id=preview_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
        simulate_failure=simulate_failure,
    )
