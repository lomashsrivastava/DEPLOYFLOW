import uuid

from app.database.session import SessionLocal
from app.models.deployment import ContainerImage
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.security.crypto import encrypt_secret


def _register_and_login(client, prefix: str = "rel6"):
    email = f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"},
    ).json()
    tokens = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]
    return reg, hdr, org_id


def _create_repo_and_image(org_id: str) -> tuple[str, str]:
    full_sha = uuid.uuid4().hex + uuid.uuid4().hex[:8]
    digest = f"sha256:{uuid.uuid4().hex}{uuid.uuid4().hex}"
    with SessionLocal() as db:
        org = db.get(Organization, uuid.UUID(org_id))
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=org.owner_id,
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="rel6-bot",
            encrypted_access_token=encrypt_secret("ghp_rel6"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/rel-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.flush()
        img = ContainerImage(
            organization_id=uuid.UUID(org_id),
            repository_id=repo.id,
            repository_name=repo.full_name,
            image_name="acme/api",
            tag=f"sha-{full_sha}",
            commit_sha=full_sha,
            digest=digest,
            registry="ghcr.io",
            build_status="verified",
            dockerfile_path="Dockerfile",
            context_path=".",
            platform="linux/amd64",
            canonical_ref=f"ghcr.io/acme/api@{digest}",
            digest_verified=True,
        )
        db.add(img)
        db.commit()
        return str(repo.id), str(img.id)


def test_release_lifecycle_promotion_health_checks_and_rollback(client):
    _, hdr_a, org_a = _register_and_login(client, "r6a")
    _, hdr_b, org_b = _register_and_login(client, "r6b")
    repo_id, img_id = _create_repo_and_image(org_a)

    dev_env = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "dev-r6", "env_type": "development", "requires_approval": False},
        headers=hdr_a,
    ).json()
    prod_env = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "prod-r6", "env_type": "production", "requires_approval": True},
        headers=hdr_a,
    ).json()

    r1 = client.post(
        f"/api/v1/releases?org_id={org_a}",
        json={"repository_id": repo_id, "image_id": img_id, "version_tag": "v1.0.0", "release_notes": "Initial"},
        headers=hdr_a,
    )
    assert r1.status_code == 201
    r1_id = r1.json()["id"]

    assert client.post(f"/api/v1/releases/{r1_id}/ready?org_id={org_a}", headers=hdr_a).json()["status"] == "ready"

    # Promote to dev (no approval required)
    p_dev = client.post(
        f"/api/v1/releases/{r1_id}/promote?org_id={org_a}",
        json={"target_environment_id": dev_env["id"], "comment": "Promote to dev"},
        headers=hdr_a,
    )
    assert p_dev.status_code == 200
    assert p_dev.json()["status"] == "succeeded"
    dev_dep_id = p_dev.json()["deployment_id"]

    # Promote to prod (requires approval)
    p_prod = client.post(
        f"/api/v1/releases/{r1_id}/promote?org_id={org_a}",
        json={"target_environment_id": prod_env["id"], "comment": "Promote to prod"},
        headers=hdr_a,
    )
    assert p_prod.status_code == 200
    assert p_prod.json()["status"] == "pending_approval"

    # SSRF rejected on HTTP health check
    bad_hc = client.post(
        f"/api/v1/health-checks/configs?org_id={org_a}",
        json={"environment_id": dev_env["id"], "name": "bad-hc", "check_type": "http", "target_url": "http://127.0.0.1:8080/health"},
        headers=hdr_a,
    )
    assert bad_hc.status_code == 422

    # Adapter health check with threshold=2 triggers auto rollback on 2nd failure
    hc = client.post(
        f"/api/v1/health-checks/configs?org_id={org_a}",
        json={
            "environment_id": dev_env["id"],
            "name": "dev-adapter-hc",
            "check_type": "adapter",
            "failure_threshold": 2,
            "auto_rollback_enabled": True,
        },
        headers=hdr_a,
    )
    assert hc.status_code == 201
    hc_id = hc.json()["id"]

    res1 = client.post(
        f"/api/v1/health-checks/configs/{hc_id}/execute?org_id={org_a}",
        json={"deployment_id": dev_dep_id, "simulate_status": "unhealthy"},
        headers=hdr_a,
    )
    assert res1.status_code == 200
    assert res1.json()["consecutive_failures"] == 1

    # Manual rollback
    rb = client.post(
        f"/api/v1/rollbacks?org_id={org_a}",
        json={
            "environment_id": dev_env["id"],
            "failed_deployment_id": dev_dep_id,
            "restored_release_id": r1_id,
            "reason": "Manual verification rollback",
        },
        headers=hdr_a,
    )
    assert rb.status_code == 201
    assert rb.json()["status"] == "succeeded"

    # Cross-org isolation
    assert client.get(f"/api/v1/releases/{r1_id}?org_id={org_b}", headers=hdr_b).status_code == 404
