import base64
import hashlib
import json
import secrets
import uuid
from datetime import datetime, timezone
from urllib.parse import urlencode

from fastapi import HTTPException, status
from redis import Redis
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.github import GitHubIntegration
from app.models.identity import OrganizationMember, User
from app.security.crypto import decrypt_secret, encrypt_secret
from app.services.audit_service import record_audit_event
from app.services.github_client import GitHubAPIError, GitHubClient

# Minimum GitHub OAuth scopes:
# - read:user : read authenticated GitHub user ID and login
# - repo      : discover private/public repositories and manage repository webhooks
GITHUB_OAUTH_SCOPES = "read:user repo"

_IN_MEMORY_OAUTH_STATE: dict[str, str] = {}


def _redis_client() -> Redis | None:
    settings = get_settings()
    try:
        client = Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1.5, socket_timeout=1.5)
        client.ping()
        return client
    except Exception:
        return None


def _store_oauth_state(state: str, payload: dict[str, str], ttl_seconds: int) -> None:
    serialized = json.dumps(payload)
    r = _redis_client()
    if r is not None:
        r.setex(f"deployflow:oauth:github:{state}", ttl_seconds, serialized)
    else:
        _IN_MEMORY_OAUTH_STATE[state] = serialized


def _consume_oauth_state(state: str) -> dict[str, str] | None:
    key = f"deployflow:oauth:github:{state}"
    r = _redis_client()
    if r is not None:
        raw = r.getdel(key)
        if raw is not None:
            return json.loads(raw.decode("utf-8"))
        return None
    raw_mem = _IN_MEMORY_OAUTH_STATE.pop(state, None)
    return json.loads(raw_mem) if raw_mem else None


def _generate_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _ensure_github_oauth_configured() -> None:
    settings = get_settings()
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GitHub OAuth is not configured on this server (missing GITHUB_CLIENT_ID or GITHUB_CLIENT_SECRET).",
        )


def initiate_github_oauth(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user: User,
    ip_address: str | None = None,
) -> tuple[str, str]:
    _ensure_github_oauth_configured()
    settings = get_settings()

    state = secrets.token_urlsafe(32)
    code_verifier, code_challenge = _generate_pkce_pair()

    _store_oauth_state(
        state,
        {
            "organization_id": str(organization_id),
            "user_id": str(user.id),
            "code_verifier": code_verifier,
        },
        ttl_seconds=settings.GITHUB_OAUTH_STATE_TTL,
    )

    params = urlencode(
        {
            "client_id": settings.GITHUB_CLIENT_ID,
            "redirect_uri": settings.GITHUB_OAUTH_CALLBACK_URL,
            "scope": GITHUB_OAUTH_SCOPES,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
    )
    auth_url = f"{settings.GITHUB_OAUTH_BASE_URL.rstrip('/')}/login/oauth/authorize?{params}"

    record_audit_event(
        db,
        action="github.oauth_initiated",
        resource_type="github_integration",
        organization_id=organization_id,
        actor_user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    return auth_url, state


def complete_github_oauth(
    db: Session,
    *,
    code: str | None,
    state: str | None,
    ip_address: str | None = None,
    github_client: GitHubClient | None = None,
) -> GitHubIntegration:
    _ensure_github_oauth_configured()
    if not state or not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing OAuth state or authorization code.",
        )

    state_data = _consume_oauth_state(state)
    if state_data is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid, expired, or already used OAuth state.",
        )

    org_id = uuid.UUID(state_data["organization_id"])
    user_id = uuid.UUID(state_data["user_id"])
    code_verifier = state_data["code_verifier"]

    # Re-verify organization membership and admin/owner role
    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == user_id,
        )
        .first()
    )
    if member is None or member.role not in ("owner", "admin"):
        record_audit_event(
            db,
            action="github.oauth_failed",
            resource_type="github_integration",
            organization_id=org_id,
            actor_user_id=user_id,
            ip_address=ip_address,
            metadata={"reason": "unauthorized_organization_membership"},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not authorized to connect GitHub for this organization.",
        )

    settings = get_settings()
    client = github_client or GitHubClient()
    try:
        token_payload = client.exchange_oauth_code(
            client_id=settings.GITHUB_CLIENT_ID,
            client_secret=settings.GITHUB_CLIENT_SECRET,
            code=code,
            redirect_uri=settings.GITHUB_OAUTH_CALLBACK_URL,
            code_verifier=code_verifier,
        )
        access_token = token_payload["access_token"]
        gh_user = client.get_authenticated_user(access_token)
    except GitHubAPIError as exc:
        record_audit_event(
            db,
            action="github.oauth_failed",
            resource_type="github_integration",
            organization_id=org_id,
            actor_user_id=user_id,
            ip_address=ip_address,
            metadata={"reason": exc.message},
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.message) from exc

    encrypted_token = encrypt_secret(access_token)
    now = datetime.now(timezone.utc)

    integration = (
        db.query(GitHubIntegration)
        .filter(
            GitHubIntegration.organization_id == org_id,
            GitHubIntegration.github_user_id == int(gh_user["id"]),
        )
        .first()
    )
    if integration is None:
        integration = GitHubIntegration(
            organization_id=org_id,
            user_id=user_id,
            github_user_id=int(gh_user["id"]),
            github_account_login=str(gh_user["login"]),
            avatar_url=gh_user.get("avatar_url"),
            encrypted_access_token=encrypted_token,
            token_scopes=token_payload.get("scope") or GITHUB_OAUTH_SCOPES,
            status="connected",
            last_validated_at=now,
            last_error=None,
        )
        db.add(integration)
    else:
        integration.user_id = user_id
        integration.github_account_login = str(gh_user["login"])
        integration.avatar_url = gh_user.get("avatar_url")
        integration.encrypted_access_token = encrypted_token
        integration.token_scopes = token_payload.get("scope") or integration.token_scopes
        integration.status = "connected"
        integration.last_validated_at = now
        integration.last_error = None

    db.flush()
    record_audit_event(
        db,
        action="github.oauth_completed",
        resource_type="github_integration",
        resource_id=str(integration.id),
        organization_id=org_id,
        actor_user_id=user_id,
        ip_address=ip_address,
        metadata={"github_login": integration.github_account_login},
    )
    db.commit()
    db.refresh(integration)
    return integration


def list_integrations(db: Session, *, organization_id: uuid.UUID) -> list[GitHubIntegration]:
    return (
        db.query(GitHubIntegration)
        .filter(GitHubIntegration.organization_id == organization_id)
        .order_by(GitHubIntegration.created_at.desc())
        .all()
    )


def get_integration(
    db: Session,
    *,
    organization_id: uuid.UUID,
    integration_id: uuid.UUID,
) -> GitHubIntegration:
    integration = (
        db.query(GitHubIntegration)
        .filter(
            GitHubIntegration.id == integration_id,
            GitHubIntegration.organization_id == organization_id,
        )
        .first()
    )
    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GitHub integration not found.",
        )
    return integration


def validate_integration(
    db: Session,
    *,
    organization_id: uuid.UUID,
    integration_id: uuid.UUID,
    actor: User,
    github_client: GitHubClient | None = None,
) -> GitHubIntegration:
    integration = get_integration(db, organization_id=organization_id, integration_id=integration_id)
    if integration.status == "disconnected":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Integration has been disconnected.",
        )

    token = decrypt_secret(integration.encrypted_access_token)
    client = github_client or GitHubClient()
    now = datetime.now(timezone.utc)
    try:
        gh_user = client.get_authenticated_user(token)
        integration.github_account_login = str(gh_user["login"])
        integration.avatar_url = gh_user.get("avatar_url")
        integration.status = "connected"
        integration.last_validated_at = now
        integration.last_error = None
    except GitHubAPIError as exc:
        integration.status = "invalid" if exc.status_code in (401, 403) else integration.status
        integration.last_validated_at = now
        integration.last_error = exc.message

    record_audit_event(
        db,
        action="github.integration_validated",
        resource_type="github_integration",
        resource_id=str(integration.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        metadata={"status": integration.status},
    )
    db.commit()
    db.refresh(integration)
    return integration


def disconnect_integration(
    db: Session,
    *,
    organization_id: uuid.UUID,
    integration_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
) -> None:
    integration = get_integration(db, organization_id=organization_id, integration_id=integration_id)
    integration.status = "disconnected"
    # Overwrite encrypted credential with empty encrypted marker so old token cannot be reused
    integration.encrypted_access_token = encrypt_secret("")
    integration.last_error = "Disconnected by administrator."

    record_audit_event(
        db,
        action="github.integration_disconnected",
        resource_type="github_integration",
        resource_id=str(integration.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"github_login": integration.github_account_login},
    )
    db.commit()
