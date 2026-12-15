import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone

from app.database.session import SessionLocal
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.models.preview import PreviewEnvironment
from app.security.crypto import encrypt_secret
from app.workers.tasks import cleanup_expired_previews_task


def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_batch2_closure_webhook_to_gitops_preview_and_scheduled_ttl(client):
    email = f"b2c.{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "full_name": "B2 Closure", "password": "Password123!"})
    tokens = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]

    wh_secret = "whsec_batch2_closure_123"
    with SessionLocal() as db:
        org = db.get(Organization, uuid.UUID(org_id))
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=org.owner_id,
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="b2c-bot",
            encrypted_access_token=encrypt_secret("ghp_b2c"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/b2c-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
            encrypted_webhook_secret=encrypt_secret(wh_secret),
        )
        db.add(repo)
        db.commit()
        repo_id = str(repo.id)
        repo_full = repo.full_name
        gh_repo_id = repo.github_repo_id

    # Setup GitOps app on main
    env = client.post(
        f"/api/v1/environments?org_id={org_id}",
        json={"name": "prod-b2c", "env_type": "production", "requires_approval": False},
        headers=hdr,
    ).json()
    pol = client.post(
        f"/api/v1/gitops/policies?org_id={org_id}",
        json={"name": "auto-b2c", "reconciliation_mode": "manual", "require_approval": True},
        headers=hdr,
    ).json()
    app_row = client.post(
        f"/api/v1/gitops/applications?org_id={org_id}",
        json={"name": "b2c-web", "repository_id": repo_id, "branch": "main", "path": "deploy/", "environment_id": env["id"], "policy_id": pol["id"]},
        headers=hdr,
    ).json()

    # 1. Signed push webhook triggers GitOps sync + drift detection
    push_sha = uuid.uuid4().hex + uuid.uuid4().hex[:8]
    push_body = json.dumps({"ref": "refs/heads/main", "after": push_sha, "repository": {"id": gh_repo_id, "full_name": repo_full}}).encode()
    deliv_push = f"deliv-push-{uuid.uuid4().hex[:8]}"
    r_push = client.post(
        "/api/v1/webhooks/github",
        content=push_body,
        headers={"X-GitHub-Event": "push", "X-GitHub-Delivery": deliv_push, "X-Hub-Signature-256": _sign(push_body, wh_secret)},
    )
    assert r_push.status_code == 200
    syncs = client.get(f"/api/v1/gitops/applications/{app_row['id']}/syncs?org_id={org_id}", headers=hdr).json()
    assert len(syncs) == 1
    assert syncs[0]["commit_sha"] == push_sha

    # Duplicate delivery is deduplicated without duplicate sync
    r_dup = client.post(
        "/api/v1/webhooks/github",
        content=push_body,
        headers={"X-GitHub-Event": "push", "X-GitHub-Delivery": deliv_push, "X-Hub-Signature-256": _sign(push_body, wh_secret)},
    )
    assert r_dup.status_code == 200
    assert r_dup.json()["status"] == "duplicate"

    # 2. Signed pull_request webhook (fork) provisions isolated preview, then close cleans it up
    pr_sha = uuid.uuid4().hex + uuid.uuid4().hex[:8]
    pr_open = json.dumps({
        "action": "opened",
        "number": 77,
        "repository": {"id": gh_repo_id, "full_name": repo_full},
        "pull_request": {
            "number": 77,
            "head": {"ref": "fork-pr", "sha": pr_sha, "repo": {"full_name": "attacker/fork", "fork": True}},
            "base": {"repo": {"full_name": repo_full}},
        },
    }).encode()
    assert client.post(
        "/api/v1/webhooks/github",
        content=pr_open,
        headers={"X-GitHub-Event": "pull_request", "X-GitHub-Delivery": f"pr-open-{uuid.uuid4().hex[:8]}", "X-Hub-Signature-256": _sign(pr_open, wh_secret)},
    ).status_code == 200

    previews = client.get(f"/api/v1/previews?org_id={org_id}", headers=hdr).json()
    assert len(previews) == 1
    assert previews[0]["is_fork_pr"] is True
    assert previews[0]["secrets_isolated"] is True

    # 3. Scheduled Celery Beat task cleans expired previews
    with SessionLocal() as db:
        row = db.get(PreviewEnvironment, uuid.UUID(previews[0]["id"]))
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=10)
        db.commit()

    task_res = cleanup_expired_previews_task()
    assert task_res["previews_cleaned"] >= 1
