import uuid
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.core.config import get_settings
from app.database.session import get_db
from app.middleware.rate_limit import enforce_auth_rate_limit
from app.schemas.github import GitHubConnectResponse, GitHubIntegrationResponse
from app.security.ssrf import validate_safe_redirect_url
from app.services import github_oauth_service

router = APIRouter(prefix="/integrations/github", tags=["github-integrations"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get(
    "/connect",
    response_model=GitHubConnectResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def connect_github(
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> GitHubConnectResponse:
    auth_url, state = github_oauth_service.initiate_github_oauth(
        db,
        organization_id=ctx.organization.id,
        user=ctx.user,
        ip_address=_client_ip(request),
    )
    return GitHubConnectResponse(authorization_url=auth_url, state=state)


@router.get("/callback")
def github_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    frontend_base = settings.FRONTEND_URL.rstrip("/")
    if error:
        target = f"{frontend_base}/repositories?{urlencode({'github_status': 'error', 'reason': error})}"
        validate_safe_redirect_url(target, frontend_base)
        return RedirectResponse(url=target, status_code=status.HTTP_302_FOUND)

    try:
        integration = github_oauth_service.complete_github_oauth(
            db,
            code=code,
            state=state,
            ip_address=_client_ip(request),
        )
        target = (
            f"{frontend_base}/repositories?"
            f"{urlencode({'github_status': 'connected', 'login': integration.github_account_login})}"
        )
        validate_safe_redirect_url(target, frontend_base)
        return RedirectResponse(url=target, status_code=status.HTTP_302_FOUND)
    except HTTPException as exc:
        target = (
            f"{frontend_base}/repositories?"
            f"{urlencode({'github_status': 'error', 'reason': str(exc.detail)})}"
        )
        validate_safe_redirect_url(target, frontend_base)
        return RedirectResponse(url=target, status_code=status.HTTP_302_FOUND)


@router.get("", response_model=list[GitHubIntegrationResponse])
def list_github_integrations(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[GitHubIntegrationResponse]:
    items = github_oauth_service.list_integrations(db, organization_id=ctx.organization.id)
    return [GitHubIntegrationResponse.model_validate(i) for i in items]


@router.get("/{integration_id}", response_model=GitHubIntegrationResponse)
def get_github_integration(
    integration_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> GitHubIntegrationResponse:
    item = github_oauth_service.get_integration(
        db, organization_id=ctx.organization.id, integration_id=integration_id
    )
    return GitHubIntegrationResponse.model_validate(item)


@router.post(
    "/{integration_id}/validate",
    response_model=GitHubIntegrationResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def validate_github_integration(
    integration_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> GitHubIntegrationResponse:
    item = github_oauth_service.validate_integration(
        db,
        organization_id=ctx.organization.id,
        integration_id=integration_id,
        actor=ctx.user,
    )
    return GitHubIntegrationResponse.model_validate(item)


@router.delete("/{integration_id}", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_github_integration(
    integration_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> None:
    github_oauth_service.disconnect_integration(
        db,
        organization_id=ctx.organization.id,
        integration_id=integration_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
