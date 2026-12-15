import uuid

from app.database.session import SessionLocal
from app.models.deployment import ContainerImage
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.security.crypto import encrypt_secret


def test_phase11_production_readiness_report_no_secrets(client):
    res = client.get("/api/v1/readiness-report")
    assert res.status_code == 200
    body = res.json()
    assert body["overall_status"] in {"ready", "degraded", "optional_dependency_unavailable"}
    assert body["checks"]["database"]["status"] == "ready"
    assert body["checks"]["redis"]["status"] == "ready"
    assert body["checks"]["migrations"]["status"] == "ready"
    assert body["checks"]["encryption_keys"]["status"] == "ready"
    assert "SECRET" not in res.text.upper() or "JWT_SECRET_KEY" not in res.text


def test_phase11_end_to_end_mvp_user_journeys(client):
    # Journey A: Auth + Org + RBAC
    email = f"e2e11.{uuid.uuid4().hex[:8]}@example.com"
    assert client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "E2E User", "password": "Password123!"},
    ).status_code == 201
    tokens = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]

    # Journey B & C: Repo + Verified Image + SBOM
    full_sha = uuid.uuid4().hex + uuid.uuid4().hex[:8]
    digest = f"sha256:{uuid.uuid4().hex}{uuid.uuid4().hex}"
    with SessionLocal() as db:
        org = db.get(Organization, uuid.UUID(org_id))
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=org.owner_id,
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="e2e11-bot",
            encrypted_access_token=encrypt_secret("ghp_e2e11"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/e2e-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.flush()
        img = ContainerImage(
            organization_id=uuid.UUID(org_id),
            repository_id=repo.id,
            repository_name=repo.full_name,
            image_name="acme/e2e-app",
            tag=f"sha-{full_sha}",
            commit_sha=full_sha,
            digest=digest,
            registry="ghcr.io",
            build_status="verified",
            dockerfile_path="Dockerfile",
            context_path=".",
            platform="linux/amd64",
            canonical_ref=f"ghcr.io/acme/e2e-app@{digest}",
            digest_verified=True,
        )
        db.add(img)
        db.commit()
        repo_id, img_id = str(repo.id), str(img.id)

    # Journey D & E: Environment -> Target -> Release -> Promotion -> Health Check
    env = client.post(
        f"/api/v1/environments?org_id={org_id}",
        json={"name": "staging-e2e11", "env_type": "staging", "requires_approval": False},
        headers=hdr,
    ).json()
    rel = client.post(
        f"/api/v1/releases?org_id={org_id}",
        json={"repository_id": repo_id, "image_id": img_id, "version_tag": "v11.0.0"},
        headers=hdr,
    ).json()
    promo = client.post(
        f"/api/v1/releases/{rel['id']}/promote?org_id={org_id}",
        json={"target_environment_id": env["id"]},
        headers=hdr,
    )
    assert promo.status_code == 200

    # Journey F, G, H: Security Scan + Observability Metrics + Readiness
    assert client.post(
        f"/api/v1/security/scans?org_id={org_id}",
        json={"scanner": "trivy", "scan_type": "image", "image_id": img_id, "simulate_findings": []},
        headers=hdr,
    ).status_code == 201
    assert client.get(f"/api/v1/observability/metrics?org_id={org_id}", headers=hdr).status_code == 200
