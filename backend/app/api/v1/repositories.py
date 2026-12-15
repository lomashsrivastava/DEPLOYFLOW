import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.core.config import get_settings
from app.database.session import get_db
from app.middleware.rate_limit import enforce_auth_rate_limit
from app.schemas.github import (
    RepositoryListResponse,
    RepositoryResponse,
    RepositorySyncResult,
    RepositoryUpdateRequest,
    WebhookRegisterRequest,
    WebhookStatusResponse,
)
from app.services import github_repo_service

router = APIRouter(prefix="/repositories", tags=["repositories"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("", response_model=RepositoryListResponse)
def list_repositories(
    search: str | None = Query(default=None),
    visibility: str | None = Query(default=None, pattern="^(public|private)$"),
    archived: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> RepositoryListResponse:
    items, total = github_repo_service.list_repositories(
        db,
        organization_id=ctx.organization.id,
        search=search,
        visibility=visibility,
        archived=archived,
        page=page,
        per_page=per_page,
    )
    return RepositoryListResponse(
        items=[RepositoryResponse.model_validate(r) for r in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post(
    "/sync",
    response_model=RepositorySyncResult,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def sync_repositories(
    request: Request,
    integration_id: uuid.UUID | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> RepositorySyncResult:
    return github_repo_service.sync_organization_repositories(
        db,
        organization_id=ctx.organization.id,
        actor=ctx.user,
        integration_id=integration_id,
        ip_address=_client_ip(request),
    )


@router.get("/{repository_id}", response_model=RepositoryResponse)
def get_repository(
    repository_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> RepositoryResponse:
    repo = github_repo_service.get_repository(
        db, organization_id=ctx.organization.id, repository_id=repository_id
    )
    return RepositoryResponse.model_validate(repo)


@router.post(
    "/{repository_id}/sync",
    response_model=RepositorySyncResult,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def sync_single_repository(
    repository_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> RepositorySyncResult:
    repo = github_repo_service.get_repository(
        db, organization_id=ctx.organization.id, repository_id=repository_id
    )
    return github_repo_service.sync_organization_repositories(
        db,
        organization_id=ctx.organization.id,
        actor=ctx.user,
        integration_id=repo.integration_id,
        ip_address=_client_ip(request),
    )


@router.patch("/{repository_id}", response_model=RepositoryResponse)
def update_repository(
    repository_id: uuid.UUID,
    payload: RepositoryUpdateRequest,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> RepositoryResponse:
    repo = github_repo_service.get_repository(
        db, organization_id=ctx.organization.id, repository_id=repository_id
    )
    if payload.default_branch is not None:
        repo.default_branch = payload.default_branch.strip()
    if payload.is_active is not None:
        repo.is_active = payload.is_active
    db.commit()
    db.refresh(repo)
    return RepositoryResponse.model_validate(repo)


@router.post(
    "/{repository_id}/webhook",
    response_model=WebhookStatusResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def register_webhook(
    repository_id: uuid.UUID,
    request: Request,
    payload: WebhookRegisterRequest | None = None,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> WebhookStatusResponse:
    return github_repo_service.register_repository_webhook(
        db,
        organization_id=ctx.organization.id,
        repository_id=repository_id,
        actor=ctx.user,
        events=payload.events if payload else None,
        ip_address=_client_ip(request),
    )


@router.get("/{repository_id}/webhook", response_model=WebhookStatusResponse)
def get_webhook_status(
    repository_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> WebhookStatusResponse:
    repo = github_repo_service.get_repository(
        db, organization_id=ctx.organization.id, repository_id=repository_id
    )
    settings = get_settings()
    return WebhookStatusResponse(
        repository_id=repo.id,
        webhook_id=repo.webhook_id,
        webhook_status=repo.webhook_status,
        webhook_error=repo.webhook_error,
        last_delivery_at=repo.last_delivery_at,
        last_delivery_status=repo.last_delivery_status,
        callback_url_configured=bool(settings.GITHUB_WEBHOOK_CALLBACK_URL),
    )


@router.delete("/{repository_id}/webhook", response_model=WebhookStatusResponse)
def delete_webhook(
    repository_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> WebhookStatusResponse:
    return github_repo_service.remove_repository_webhook(
        db,
        organization_id=ctx.organization.id,
        repository_id=repository_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
