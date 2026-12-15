import secrets
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.github import GitHubIntegration, Repository
from app.models.identity import User
from app.schemas.github import RepositorySyncResult, WebhookStatusResponse
from app.security.crypto import decrypt_secret, encrypt_secret
from app.security.ssrf import SSRFValidationError, validate_webhook_destination_url
from app.services.audit_service import record_audit_event
from app.services.github_client import GitHubAPIError, GitHubClient


def _parse_github_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _get_active_integration(
    db: Session,
    *,
    organization_id: uuid.UUID,
    integration_id: uuid.UUID | None = None,
) -> GitHubIntegration:
    q = db.query(GitHubIntegration).filter(
        GitHubIntegration.organization_id == organization_id,
        GitHubIntegration.status == "connected",
    )
    if integration_id is not None:
        q = q.filter(GitHubIntegration.id == integration_id)
    integration = q.order_by(GitHubIntegration.updated_at.desc()).first()
    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active GitHub integration found for this organization.",
        )
    return integration


def sync_organization_repositories(
    db: Session,
    *,
    organization_id: uuid.UUID,
    actor: User,
    integration_id: uuid.UUID | None = None,
    ip_address: str | None = None,
    github_client: GitHubClient | None = None,
) -> RepositorySyncResult:
    integration = _get_active_integration(
        db, organization_id=organization_id, integration_id=integration_id
    )
    token = decrypt_secret(integration.encrypted_access_token)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stored GitHub token is empty or revoked.",
        )

    record_audit_event(
        db,
        action="repository.sync_initiated",
        resource_type="github_integration",
        resource_id=str(integration.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.flush()

    client = github_client or GitHubClient()
    discovered: list[dict] = []
    errors: list[str] = []
    try:
        page = 1
        while page <= 20:  # bounded pagination cap
            batch = client.list_repositories(token, page=page, per_page=100)
            if not batch:
                break
            discovered.extend(batch)
            if len(batch) < 100:
                break
            page += 1
    except GitHubAPIError as exc:
        if exc.status_code in (401, 403):
            integration.status = "invalid"
            integration.last_error = exc.message
        record_audit_event(
            db,
            action="repository.sync_failed",
            resource_type="github_integration",
            resource_id=str(integration.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={"error": exc.message},
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.message) from exc

    now = datetime.now(timezone.utc)
    created_count = 0
    updated_count = 0
    archived_count = 0
    seen_github_ids: set[int] = set()

    for item in discovered:
        gh_id = int(item["id"])
        seen_github_ids.add(gh_id)
        is_archived = bool(item.get("archived", False))
        if is_archived:
            archived_count += 1

        existing = (
            db.query(Repository)
            .filter(
                Repository.organization_id == organization_id,
                Repository.github_repo_id == gh_id,
            )
            .first()
        )
        owner_login = (item.get("owner") or {}).get("login")
        sync_status = "archived" if is_archived else "synced"

        if existing is None:
            repo = Repository(
                organization_id=organization_id,
                integration_id=integration.id,
                github_repo_id=gh_id,
                owner_login=owner_login,
                name=item.get("name"),
                full_name=str(item["full_name"]),
                html_url=item.get("html_url"),
                description=item.get("description"),
                language=item.get("language"),
                default_branch=item.get("default_branch") or "main",
                is_private=bool(item.get("private", True)),
                is_archived=is_archived,
                is_active=True,
                pushed_at=_parse_github_dt(item.get("pushed_at")),
                sync_status=sync_status,
                sync_error=None,
                last_synced_at=now,
            )
            db.add(repo)
            created_count += 1
        else:
            existing.integration_id = integration.id
            existing.owner_login = owner_login
            existing.name = item.get("name")
            existing.full_name = str(item["full_name"])
            existing.html_url = item.get("html_url")
            existing.description = item.get("description")
            existing.language = item.get("language")
            existing.default_branch = item.get("default_branch") or existing.default_branch
            existing.is_private = bool(item.get("private", True))
            existing.is_archived = is_archived
            existing.pushed_at = _parse_github_dt(item.get("pushed_at"))
            existing.sync_status = sync_status
            existing.sync_error = None
            existing.last_synced_at = now
            updated_count += 1

    # Detect repositories previously linked to this integration that are no longer accessible;
    # never hard-delete to preserve pipeline/deployment history.
    inaccessible_count = 0
    existing_org_repos = (
        db.query(Repository)
        .filter(
            Repository.organization_id == organization_id,
            Repository.integration_id == integration.id,
        )
        .all()
    )
    for repo in existing_org_repos:
        if repo.github_repo_id not in seen_github_ids:
            repo.sync_status = "inaccessible"
            repo.is_active = False
            repo.sync_error = "Repository is no longer accessible via the connected GitHub account."
            inaccessible_count += 1

    record_audit_event(
        db,
        action="repository.sync_completed",
        resource_type="github_integration",
        resource_id=str(integration.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={
            "synced_count": len(discovered),
            "created_count": created_count,
            "updated_count": updated_count,
            "inaccessible_count": inaccessible_count,
        },
    )
    db.commit()

    return RepositorySyncResult(
        synced_count=len(discovered),
        created_count=created_count,
        updated_count=updated_count,
        archived_count=archived_count,
        inaccessible_count=inaccessible_count,
        errors=errors,
    )


def list_repositories(
    db: Session,
    *,
    organization_id: uuid.UUID,
    search: str | None = None,
    visibility: str | None = None,
    archived: bool | None = None,
    page: int = 1,
    per_page: int = 20,
) -> tuple[list[Repository], int]:
    q = db.query(Repository).filter(Repository.organization_id == organization_id)

    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Repository.full_name.ilike(pattern),
                Repository.description.ilike(pattern),
                Repository.language.ilike(pattern),
            )
        )
    if visibility == "private":
        q = q.filter(Repository.is_private.is_(True))
    elif visibility == "public":
        q = q.filter(Repository.is_private.is_(False))
    if archived is not None:
        q = q.filter(Repository.is_archived.is_(archived))

    total = q.count()
    items = (
        q.order_by(Repository.pushed_at.desc().nullslast(), Repository.full_name.asc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return items, total


def get_repository(
    db: Session,
    *,
    organization_id: uuid.UUID,
    repository_id: uuid.UUID,
) -> Repository:
    repo = (
        db.query(Repository)
        .filter(
            Repository.id == repository_id,
            Repository.organization_id == organization_id,
        )
        .first()
    )
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )
    return repo


def register_repository_webhook(
    db: Session,
    *,
    organization_id: uuid.UUID,
    repository_id: uuid.UUID,
    actor: User,
    events: list[str] | None = None,
    ip_address: str | None = None,
    github_client: GitHubClient | None = None,
) -> WebhookStatusResponse:
    settings = get_settings()
    repo = get_repository(db, organization_id=organization_id, repository_id=repository_id)

    if not settings.GITHUB_WEBHOOK_CALLBACK_URL:
        repo.webhook_status = "manual_required"
        repo.webhook_error = "GITHUB_WEBHOOK_CALLBACK_URL is not configured."
        db.commit()
        return WebhookStatusResponse(
            repository_id=repo.id,
            webhook_id=repo.webhook_id,
            webhook_status=repo.webhook_status,
            webhook_error=repo.webhook_error,
            last_delivery_at=repo.last_delivery_at,
            last_delivery_status=repo.last_delivery_status,
            callback_url_configured=False,
            manual_setup_instructions=(
                "Configure a public HTTPS URL in GITHUB_WEBHOOK_CALLBACK_URL (e.g. via cloudflared/ngrok "
                "or production ingress) pointing to /api/v1/webhooks/github."
            ),
        )

    try:
        callback_url = validate_webhook_destination_url(settings.GITHUB_WEBHOOK_CALLBACK_URL)
    except SSRFValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    integration = _get_active_integration(
        db, organization_id=organization_id, integration_id=repo.integration_id
    )
    token = decrypt_secret(integration.encrypted_access_token)
    raw_secret = secrets.token_hex(32)
    encrypted_secret = encrypt_secret(raw_secret)

    client = github_client or GitHubClient()
    try:
        hook = client.create_repository_webhook(
            token,
            full_name=repo.full_name,
            callback_url=callback_url,
            webhook_secret=raw_secret,
            events=events,
        )
        repo.webhook_id = int(hook["id"])
        repo.encrypted_webhook_secret = encrypted_secret
        repo.webhook_status = "registered"
        repo.webhook_error = None

        record_audit_event(
            db,
            action="webhook.registered",
            resource_type="repository",
            resource_id=str(repo.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={"webhook_id": repo.webhook_id, "repo": repo.full_name},
        )
        db.commit()
    except GitHubAPIError as exc:
        repo.webhook_status = "manual_required" if exc.status_code in (403, 404) else "error"
        repo.webhook_error = exc.message
        record_audit_event(
            db,
            action="webhook.registration_failed",
            resource_type="repository",
            resource_id=str(repo.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={"error": exc.message},
        )
        db.commit()

    db.refresh(repo)
    return WebhookStatusResponse(
        repository_id=repo.id,
        webhook_id=repo.webhook_id,
        webhook_status=repo.webhook_status,
        webhook_error=repo.webhook_error,
        last_delivery_at=repo.last_delivery_at,
        last_delivery_status=repo.last_delivery_status,
        callback_url_configured=True,
        manual_setup_instructions=(
            "GitHub returned insufficient permissions for automatic registration. "
            "Add the webhook manually in GitHub Repository Settings -> Webhooks."
            if repo.webhook_status == "manual_required"
            else None
        ),
    )


def remove_repository_webhook(
    db: Session,
    *,
    organization_id: uuid.UUID,
    repository_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
    github_client: GitHubClient | None = None,
) -> WebhookStatusResponse:
    repo = get_repository(db, organization_id=organization_id, repository_id=repository_id)

    if repo.webhook_id is not None and repo.integration_id is not None:
        try:
            integration = _get_active_integration(
                db, organization_id=organization_id, integration_id=repo.integration_id
            )
            token = decrypt_secret(integration.encrypted_access_token)
            client = github_client or GitHubClient()
            client.delete_repository_webhook(token, full_name=repo.full_name, webhook_id=repo.webhook_id)
        except (HTTPException, GitHubAPIError):
            # Proceed with local deactivation even if remote hook was already removed
            pass

    repo.webhook_id = None
    repo.encrypted_webhook_secret = None
    repo.webhook_status = "disabled"
    repo.webhook_error = None

    record_audit_event(
        db,
        action="webhook.removed",
        resource_type="repository",
        resource_id=str(repo.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(repo)

    settings = get_settings()
    return WebhookStatusResponse(
        repository_id=repo.id,
        webhook_id=None,
        webhook_status=repo.webhook_status,
        webhook_error=None,
        last_delivery_at=repo.last_delivery_at,
        last_delivery_status=repo.last_delivery_status,
        callback_url_configured=bool(settings.GITHUB_WEBHOOK_CALLBACK_URL),
    )
