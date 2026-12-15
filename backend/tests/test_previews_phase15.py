import uuid
from datetime import datetime, timedelta, timezone

from app.database.session import SessionLocal
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.models.preview import PreviewEnvironment
from app.security.crypto import encrypt_secret


def _register_and_login(client, prefix: str = "prev15"):
    email = f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"})
    tokens = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]
    return hdr, org_id


def _create_repo(org_id: str) -> str:
    with SessionLocal() as db:
        org = db.get(Organization, uuid.UUID(org_id))
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=org.owner_id,
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="prev-bot",
            encrypted_access_token=encrypt_secret("ghp_prev15"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/prev-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.commit()
        return str(repo.id)


def test_preview_pr_lifecycle_fork_security_ttl_and_idempotent_cleanup(client):
    hdr_a, org_a = _register_and_login(client, "pr15a")
    hdr_b, org_b = _register_and_login(client, "pr15b")
    repo_id = _create_repo(org_a)
    sha1 = uuid.uuid4().hex + uuid.uuid4().hex[:8]
    sha2 = uuid.uuid4().hex + uuid.uuid4().hex[:8]

    # Fork PR cannot use kubernetes/docker_local privileged adapters
    fork_bad = client.post(
        f"/api/v1/previews?org_id={org_a}",
        json={
            "repository_id": repo_id,
            "pr_number": 42,
            "branch": "fork-feat",
            "commit_sha": sha1,
            "is_fork_pr": True,
            "adapter_type": "kubernetes",
        },
        headers=hdr_a,
    )
    assert fork_bad.status_code == 403

    # PR opened -> synchronize -> closed via webhook-event
    opened = client.post(
        f"/api/v1/previews/webhook-event?org_id={org_a}",
        json={
            "repository_id": repo_id,
            "action": "opened",
            "pr_number": 101,
            "branch": "feat/login",
            "commit_sha": sha1,
            "is_fork_pr": True,
        },
        headers=hdr_a,
    )
    assert opened.status_code == 200
    assert opened.json()["status"] == "ready"
    assert opened.json()["secrets_isolated"] is True
    p_id = opened.json()["id"]

    synced = client.post(
        f"/api/v1/previews/webhook-event?org_id={org_a}",
        json={
            "repository_id": repo_id,
            "action": "synchronize",
            "pr_number": 101,
            "branch": "feat/login",
            "commit_sha": sha2,
            "is_fork_pr": True,
        },
        headers=hdr_a,
    )
    assert synced.json()["commit_sha"] == sha2

    # Failed cleanup marks cleanup_failed, retry succeeds idempotently
    fail_clean = client.post(f"/api/v1/previews/{p_id}/cleanup?org_id={org_a}&simulate_failure=true", headers=hdr_a)
    assert fail_clean.json()["status"] == "cleanup_failed"

    closed = client.post(
        f"/api/v1/previews/webhook-event?org_id={org_a}",
        json={
            "repository_id": repo_id,
            "action": "closed",
            "pr_number": 101,
            "branch": "feat/login",
            "commit_sha": sha2,
        },
        headers=hdr_a,
    )
    assert closed.json()["status"] == "cleaned"
    assert closed.json()["cleanup_status"] == "cleaned"

    # TTL expiration cleanup
    p2 = client.post(
        f"/api/v1/previews?org_id={org_a}",
        json={"repository_id": repo_id, "pr_number": 102, "branch": "ttl-test", "commit_sha": sha1},
        headers=hdr_a,
    ).json()
    with SessionLocal() as db:
        row = db.get(PreviewEnvironment, uuid.UUID(p2["id"]))
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    exp = client.post(f"/api/v1/previews/cleanup-expired?org_id={org_a}", headers=hdr_a)
    assert exp.status_code == 200
    assert len(exp.json()) == 1
    assert exp.json()[0]["status"] == "cleaned"

    # Cross-org isolation
    assert client.post(f"/api/v1/previews/{p2['id']}/cleanup?org_id={org_b}", headers=hdr_b).status_code == 404
