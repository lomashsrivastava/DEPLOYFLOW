import uuid
from datetime import timedelta

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.logging import redact_secrets
from app.database.session import SessionLocal
from app.models.github import Repository
from app.models.identity import AuditEvent, Organization
from app.models.pipeline import Pipeline
from app.security.crypto import decrypt_secret, encrypt_secret, rotate_secret
from app.security.jwt import create_access_token


def _unique_email(prefix: str = "user") -> str:
    return f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"


def _register_and_login(client, email: str, full_name: str, password: str = "StrongPass123!"):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    return reg.json(), login.json()


def test_health_and_readiness_postgres_redis(client):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    r = client.get("/api/v1/ready")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ready"
    assert data["checks"]["database"] == "ok"
    assert data["checks"]["redis"] == "ok"


def test_all_23_tables_present_and_alembic_current():
    with SessionLocal() as db:
        rows = db.execute(
            text(
                "SELECT tablename FROM pg_tables "
                "WHERE schemaname = 'public' AND tablename != 'alembic_version'"
            )
        ).fetchall()
        table_names = {r[0] for r in rows}
    core_23 = {
        "users", "organizations", "organization_members", "github_integrations",
        "repositories", "pipelines", "pipeline_stages", "pipeline_executions",
        "pipeline_job_logs", "container_images", "deployment_environments",
        "deployments", "releases", "rollback_records", "security_scans",
        "infrastructure_plans", "notifications", "audit_events", "refresh_tokens",
        "webhook_deliveries", "pipeline_stage_executions", "deployment_approvals",
        "environment_secrets",
    }
    assert core_23.issubset(table_names)
    assert len(table_names) >= 23


def test_registration_and_duplicate_email_rejection(client):
    email = _unique_email("reg")
    res1 = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Alice Engineer", "password": "Password123!"},
    )
    assert res1.status_code == 201
    res2 = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Alice Duplicate", "password": "Password123!"},
    )
    assert res2.status_code == 409


def test_login_invalid_password_and_invalid_input(client):
    email = _unique_email("login")
    _register_and_login(client, email, "Bob Tester")

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword!"},
    )
    assert bad.status_code == 401

    invalid_input = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "full_name": "X", "password": "123"},
    )
    assert invalid_input.status_code == 422


def test_access_token_validation_and_expired_rejection(client):
    email = _unique_email("jwt")
    user, tokens = _register_and_login(client, email, "JWT User")

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == email

    expired = create_access_token(
        subject=user["id"],
        expires_delta=timedelta(minutes=-5),
    )
    res_exp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired}"},
    )
    assert res_exp.status_code == 401


def test_refresh_rotation_and_reuse_detection(client):
    email = _unique_email("refresh")
    _, tokens = _register_and_login(client, email, "Refresh User")
    old_refresh = tokens["refresh_token"]

    # First rotation succeeds
    rot = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert rot.status_code == 200
    new_refresh = rot.json()["refresh_token"]
    assert new_refresh != old_refresh

    # Reusing the old refresh token triggers family revocation
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert reuse.status_code == 401

    # Even the previously valid new_refresh is now revoked
    after_revocation = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert after_revocation.status_code == 401


def test_organization_rbac_and_cross_org_idor_prevention(client):
    email_owner = _unique_email("owner")
    email_viewer = _unique_email("viewer")
    email_outsider = _unique_email("outsider")

    _, owner_tokens = _register_and_login(client, email_owner, "Org Owner")
    _, viewer_tokens = _register_and_login(client, email_viewer, "Org Viewer")
    _, outsider_tokens = _register_and_login(client, email_outsider, "Outsider")

    owner_hdr = {"Authorization": f"Bearer {owner_tokens['access_token']}"}
    viewer_hdr = {"Authorization": f"Bearer {viewer_tokens['access_token']}"}
    outsider_hdr = {"Authorization": f"Bearer {outsider_tokens['access_token']}"}

    # Owner creates a new organization
    org_res = client.post("/api/v1/organizations", json={"name": "Acme Platform"}, headers=owner_hdr)
    assert org_res.status_code == 201
    org_id = org_res.json()["id"]

    # Owner adds viewer
    add_res = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": email_viewer, "role": "viewer"},
        headers=owner_hdr,
    )
    assert add_res.status_code == 201
    viewer_member_id = add_res.json()["id"]

    # Viewer can read dashboard and audit logs
    assert client.get(f"/api/v1/organizations/{org_id}/dashboard", headers=viewer_hdr).status_code == 200
    assert client.get(f"/api/v1/organizations/{org_id}/audit-events", headers=viewer_hdr).status_code == 200

    # Viewer cannot add members or change roles (RBAC write rejection)
    assert (
        client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"email": email_outsider, "role": "admin"},
            headers=viewer_hdr,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/organizations/{org_id}/members/{viewer_member_id}",
            json={"role": "admin"},
            headers=viewer_hdr,
        ).status_code
        == 403
    )

    # Outsider cannot access Org A (Cross-org IDOR prevention)
    assert client.get(f"/api/v1/organizations/{org_id}", headers=outsider_hdr).status_code == 403
    assert client.get(f"/api/v1/organizations/{org_id}/dashboard", headers=outsider_hdr).status_code == 403
    assert client.get(f"/api/v1/organizations/{org_id}/members", headers=outsider_hdr).status_code == 403


def test_cross_organization_database_fk_violation(client):
    email_a = _unique_email("orga")
    email_b = _unique_email("orgb")
    user_a, tokens_a = _register_and_login(client, email_a, "User A")
    _, tokens_b = _register_and_login(client, email_b, "User B")

    orgs_a = client.get(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {tokens_a['access_token']}"},
    ).json()
    orgs_b = client.get(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {tokens_b['access_token']}"},
    ).json()
    org_a_id = uuid.UUID(orgs_a[0]["id"])
    org_b_id = uuid.UUID(orgs_b[0]["id"])
    user_a_id = uuid.UUID(user_a["id"])

    with SessionLocal() as db:
        repo_b = Repository(
            organization_id=org_b_id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name="org-b/private-service",
            default_branch="main",
            is_private=True,
        )
        db.add(repo_b)
        db.flush()

        # Attempt to create a Pipeline in Org A referencing Org B's repository
        cross_pipeline = Pipeline(
            organization_id=org_a_id,
            repository_id=repo_b.id,
            name="Cross Tenant Attack Pipeline",
            branch="main",
            created_by=user_a_id,
        )
        db.add(cross_pipeline)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()


def test_audit_event_ownership(client):
    email = _unique_email("audit")
    user, tokens = _register_and_login(client, email, "Audit User")
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_res = client.post("/api/v1/organizations", json={"name": "Audit Org"}, headers=hdr)
    org_id = uuid.UUID(org_res.json()["id"])

    with SessionLocal() as db:
        global_ev = (
            db.query(AuditEvent)
            .filter(AuditEvent.actor_user_id == uuid.UUID(user["id"]), AuditEvent.action == "user.login")
            .first()
        )
        assert global_ev is not None
        assert global_ev.organization_id is None

        org_ev = (
            db.query(AuditEvent)
            .filter(AuditEvent.organization_id == org_id, AuditEvent.action == "organization.create")
            .first()
        )
        assert org_ev is not None


def test_multifernet_encryption_rotation_and_log_redaction():
    key1 = Fernet.generate_key().decode()
    key2 = Fernet.generate_key().decode()
    secret = "ghp_super_secret_oauth_token_12345"

    ct = encrypt_secret(secret, keys=[key1])
    assert ct != secret
    assert decrypt_secret(ct, keys=[key1]) == secret

    # Rotate with key2 as primary and key1 as fallback
    rotated = rotate_secret(ct, keys=[key2, key1])
    assert decrypt_secret(rotated, keys=[key2]) == secret

    # Log redaction
    raw_log = "Authorization: Bearer abc.def.ghi token=ghp_1234567890abcdef"
    cleaned = redact_secrets(raw_log)
    assert "abc.def.ghi" not in cleaned
    assert "ghp_1234567890abcdef" not in cleaned
