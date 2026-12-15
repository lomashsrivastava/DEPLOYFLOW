import hashlib
import hmac
import json
import uuid

import pytest

from app.core.config import get_settings
from app.database.session import SessionLocal
from app.models.github import GitHubIntegration, Repository, WebhookDelivery
from app.models.identity import AuditEvent, OrganizationMember
from app.security.crypto import decrypt_secret, encrypt_secret
from app.security.ssrf import SSRFValidationError, validate_outbound_url, validate_safe_redirect_url
from app.services import github_oauth_service, github_repo_service
from app.services.github_client import GitHubAPIError


def _unique_email(prefix: str = "gh") -> str:
    return f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"


def _register_login_and_get_org(client, prefix: str = "gh"):
    email = _unique_email(prefix)
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert login.status_code == 200
    tokens = login.json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    orgs = client.get("/api/v1/organizations", headers=hdr).json()
    return reg.json(), hdr, orgs[0]["id"]


class FakeGitHubClient:
    def __init__(self, *, fail_token: bool = False, fail_user: bool = False, repos=None):
        self.fail_token = fail_token
        self.fail_user = fail_user
        self.repos = repos if repos is not None else [
            {
                "id": 900001,
                "name": "api-service",
                "full_name": "acme/api-service",
                "owner": {"login": "acme"},
                "html_url": "https://github.com/acme/api-service",
                "description": "Core API",
                "language": "Python",
                "default_branch": "main",
                "private": True,
                "archived": False,
                "pushed_at": "2026-12-01T10:00:00Z",
            },
            {
                "id": 900002,
                "name": "legacy-ui",
                "full_name": "acme/legacy-ui",
                "owner": {"login": "acme"},
                "html_url": "https://github.com/acme/legacy-ui",
                "description": "Old frontend",
                "language": "TypeScript",
                "default_branch": "master",
                "private": False,
                "archived": True,
                "pushed_at": "2025-06-01T10:00:00Z",
            },
        ]

    def exchange_oauth_code(self, **kwargs):
        if self.fail_token:
            raise GitHubAPIError(400, "bad_verification_code")
        return {"access_token": "gho_fake_secret_token_999", "scope": "read:user repo"}

    def get_authenticated_user(self, access_token: str):
        if self.fail_user or access_token == "bad_token":
            raise GitHubAPIError(401, "Bad credentials")
        return {"id": 424242, "login": "octocat-dev", "avatar_url": "https://avatars.githubusercontent.com/u/1"}

    def list_repositories(self, access_token: str, *, page: int = 1, per_page: int = 50):
        if page > 1:
            return []
        return self.repos

    def create_repository_webhook(self, access_token: str, **kwargs):
        return {"id": 777888, "active": True}

    def delete_repository_webhook(self, access_token: str, **kwargs):
        return None


def test_oauth_missing_credentials_returns_503(client, monkeypatch):
    _, hdr, org_id = _register_login_and_get_org(client, "nocreds")
    monkeypatch.setenv("GITHUB_CLIENT_ID", "")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "")
    get_settings.cache_clear()

    res = client.get(f"/api/v1/integrations/github/connect?org_id={org_id}", headers=hdr)
    assert res.status_code == 503
    get_settings.cache_clear()


def test_oauth_flow_pkce_state_reuse_and_token_encryption(client, monkeypatch):
    _, hdr, org_id = _register_login_and_get_org(client, "oauth")
    monkeypatch.setenv("GITHUB_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "test-client-secret")
    get_settings.cache_clear()

    # 1. Initiate OAuth
    init_res = client.get(f"/api/v1/integrations/github/connect?org_id={org_id}", headers=hdr)
    assert init_res.status_code == 200
    body = init_res.json()
    assert "code_challenge=" in body["authorization_url"]
    assert "code_challenge_method=S256" in body["authorization_url"]
    state = body["state"]

    # 2. Invalid state & missing code rejected
    with SessionLocal() as db:
        with pytest.raises(Exception):
            github_oauth_service.complete_github_oauth(
                db, code=None, state=state, github_client=FakeGitHubClient()
            )
        with pytest.raises(Exception):
            github_oauth_service.complete_github_oauth(
                db, code="code123", state="wrong-state", github_client=FakeGitHubClient()
            )

        # 3. Valid state & code succeeds, encrypts token, consumes state
        integration = github_oauth_service.complete_github_oauth(
            db, code="valid-code", state=state, github_client=FakeGitHubClient()
        )
        assert integration.github_account_login == "octocat-dev"
        assert integration.encrypted_access_token != "gho_fake_secret_token_999"
        assert decrypt_secret(integration.encrypted_access_token) == "gho_fake_secret_token_999"

        # 4. Reused state is rejected
        with pytest.raises(Exception):
            github_oauth_service.complete_github_oauth(
                db, code="valid-code", state=state, github_client=FakeGitHubClient()
            )

    # 5. API response never exposes decrypted or encrypted token
    list_res = client.get(f"/api/v1/integrations/github?org_id={org_id}", headers=hdr)
    assert list_res.status_code == 200
    assert "gho_fake_secret_token_999" not in list_res.text
    assert "encrypted_access_token" not in list_res.text
    get_settings.cache_clear()


def test_integration_rbac_validation_and_disconnect(client):
    user_owner, owner_hdr, org_id = _register_login_and_get_org(client, "ghowner")
    user_viewer, viewer_hdr, _ = _register_login_and_get_org(client, "ghviewer")
    _, outsider_hdr, _ = _register_login_and_get_org(client, "ghout")

    # Add viewer to owner's org
    client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": user_viewer["email"], "role": "viewer"},
        headers=owner_hdr,
    )

    # Seed integration directly
    with SessionLocal() as db:
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=uuid.UUID(user_owner["id"]),
            github_user_id=10101,
            github_account_login="acme-bot",
            encrypted_access_token=encrypt_secret("gho_valid_123"),
            status="connected",
        )
        db.add(integ)
        db.commit()
        integ_id = str(integ.id)

    # Viewer cannot initiate connect or disconnect
    assert client.get(f"/api/v1/integrations/github/connect?org_id={org_id}", headers=viewer_hdr).status_code == 403
    assert client.delete(f"/api/v1/integrations/github/{integ_id}?org_id={org_id}", headers=viewer_hdr).status_code == 403

    # Outsider cannot list or view
    assert client.get(f"/api/v1/integrations/github?org_id={org_id}", headers=outsider_hdr).status_code == 403

    # Validate invalid token updates status to invalid
    with SessionLocal() as db:
        from app.models.identity import User
        owner_obj = db.get(User, uuid.UUID(user_owner["id"]))
        res = github_oauth_service.validate_integration(
            db,
            organization_id=uuid.UUID(org_id),
            integration_id=uuid.UUID(integ_id),
            actor=owner_obj,
            github_client=FakeGitHubClient(fail_user=True),
        )
        assert res.status == "invalid"

    # Owner disconnects
    del_res = client.delete(f"/api/v1/integrations/github/{integ_id}?org_id={org_id}", headers=owner_hdr)
    assert del_res.status_code == 204


def test_repository_sync_search_pagination_archived_and_inaccessible(client):
    user, hdr, org_id = _register_login_and_get_org(client, "reposync")
    _, outsider_hdr, _ = _register_login_and_get_org(client, "repoout")

    with SessionLocal() as db:
        from app.models.identity import User
        actor = db.get(User, uuid.UUID(user["id"]))
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=actor.id,
            github_user_id=55511,
            github_account_login="sync-bot",
            encrypted_access_token=encrypt_secret("gho_sync_token"),
            status="connected",
        )
        db.add(integ)
        db.commit()

        # First sync: 2 repos (1 active, 1 archived)
        res1 = github_repo_service.sync_organization_repositories(
            db, organization_id=uuid.UUID(org_id), actor=actor, github_client=FakeGitHubClient()
        )
        assert res1.synced_count == 2
        assert res1.created_count == 2
        assert res1.archived_count == 1

        # Second sync with 1 repo removed -> marks inaccessible, does not hard-delete
        res2 = github_repo_service.sync_organization_repositories(
            db,
            organization_id=uuid.UUID(org_id),
            actor=actor,
            github_client=FakeGitHubClient(repos=[FakeGitHubClient().repos[0]]),
        )
        assert res2.updated_count == 1
        assert res2.inaccessible_count == 1

    # Search, filter & pagination via API
    list_all = client.get(f"/api/v1/repositories?org_id={org_id}&page=1&per_page=10", headers=hdr)
    assert list_all.status_code == 200
    assert list_all.json()["total"] == 2

    search_res = client.get(f"/api/v1/repositories?org_id={org_id}&search=api-service", headers=hdr)
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1

    priv_res = client.get(f"/api/v1/repositories?org_id={org_id}&visibility=private", headers=hdr)
    assert priv_res.status_code == 200
    assert priv_res.json()["total"] == 1

    # Cross-org isolation
    assert client.get(f"/api/v1/repositories?org_id={org_id}", headers=outsider_hdr).status_code == 403


def test_webhook_hmac_idempotency_replay_and_events(client):
    user, hdr, org_id = _register_login_and_get_org(client, "wh")
    gh_repo_id = int(uuid.uuid4().int % 1_000_000_000)
    webhook_secret = "super_secret_webhook_hmac_key_123"

    with SessionLocal() as db:
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            github_repo_id=gh_repo_id,
            full_name="acme/webhook-repo",
            default_branch="main",
            is_private=True,
            encrypted_webhook_secret=encrypt_secret(webhook_secret),
            webhook_status="registered",
        )
        db.add(repo)
        db.commit()
        repo_id = str(repo.id)

    payload_bytes = json.dumps(
        {
            "ref": "refs/heads/main",
            "after": "abc123def",
            "repository": {"id": gh_repo_id, "full_name": "acme/webhook-repo"},
            "sender": {"login": "octocat"},
        }
    ).encode("utf-8")

    sig = "sha256=" + hmac.new(webhook_secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    delivery_id = str(uuid.uuid4())

    # 1. Missing signature -> 401
    assert (
        client.post(
            "/api/v1/webhooks/github",
            content=payload_bytes,
            headers={"X-GitHub-Event": "push", "X-GitHub-Delivery": delivery_id},
        ).status_code
        == 401
    )

    # 2. Invalid signature -> 401 + audit event
    assert (
        client.post(
            "/api/v1/webhooks/github",
            content=payload_bytes,
            headers={
                "X-GitHub-Event": "push",
                "X-GitHub-Delivery": delivery_id,
                "X-Hub-Signature-256": "sha256=" + ("0" * 64),
            },
        ).status_code
        == 401
    )

    # 3. Missing delivery ID -> 400
    assert (
        client.post(
            "/api/v1/webhooks/github",
            content=payload_bytes,
            headers={"X-GitHub-Event": "push", "X-Hub-Signature-256": sig},
        ).status_code
        == 400
    )

    # 4. Valid signature -> 200 processed
    ok = client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Event": "push",
            "X-GitHub-Delivery": delivery_id,
            "X-Hub-Signature-256": sig,
        },
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "processed"

    # 5. Replay same delivery_id -> duplicate (no repeated processing)
    replay = client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Event": "push",
            "X-GitHub-Delivery": delivery_id,
            "X-Hub-Signature-256": sig,
        },
    )
    assert replay.status_code == 200
    assert replay.json()["status"] == "duplicate"

    # 6. Unsupported event -> ignored
    unsup = client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Event": "sponsorship",
            "X-GitHub-Delivery": str(uuid.uuid4()),
            "X-Hub-Signature-256": sig,
        },
    )
    assert unsup.status_code == 200
    assert unsup.json()["status"] == "ignored"

    # 7. Oversized payload -> 413
    oversized = b"x" * (get_settings().GITHUB_WEBHOOK_MAX_BODY_SIZE + 10)
    assert (
        client.post(
            "/api/v1/webhooks/github",
            content=oversized,
            headers={
                "X-GitHub-Event": "push",
                "X-GitHub-Delivery": str(uuid.uuid4()),
                "X-Hub-Signature-256": sig,
            },
        ).status_code
        == 413
    )

    # 8. Webhook status endpoint never exposes secret
    wh_status = client.get(f"/api/v1/repositories/{repo_id}/webhook?org_id={org_id}", headers=hdr)
    assert wh_status.status_code == 200
    assert webhook_secret not in wh_status.text


def test_ssrf_and_open_redirect_protection():
    with pytest.raises(SSRFValidationError):
        validate_outbound_url("http://127.0.0.1/admin")
    with pytest.raises(SSRFValidationError):
        validate_outbound_url("https://169.254.169.254/latest/meta-data/")
    with pytest.raises(SSRFValidationError):
        validate_outbound_url("https://evil.example.com/hook", allowed_hosts={"api.github.com"})
    with pytest.raises(SSRFValidationError):
        validate_safe_redirect_url("https://evil.com/phish", "http://127.0.0.1:5173")
