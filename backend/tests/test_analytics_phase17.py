import uuid

from app.database.session import SessionLocal
from app.models.deployment import ContainerImage, Deployment, DeploymentEnvironment
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.security.crypto import encrypt_secret


def _register_and_login(client, prefix: str = "ana17"):
    email = f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"})
    tokens = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]
    return hdr, org_id


def test_dora_unavailable_vs_real_calculations_and_finops_budgets(client):
    hdr_a, org_a = _register_and_login(client, "a17a")
    hdr_b, org_b = _register_and_login(client, "a17b")

    # 1. Empty org returns None (unavailable), NOT fabricated 0
    empty_dora = client.get(f"/api/v1/analytics/dora?org_id={org_a}", headers=hdr_a).json()
    assert empty_dora["data_available"] is False
    assert empty_dora["deployment_frequency_per_day"] is None
    assert empty_dora["change_failure_rate_pct"] is None

    # 2. Seed 2 deployments (1 succeeded, 1 failed) -> CFR = 50.0%
    with SessionLocal() as db:
        org = db.get(Organization, uuid.UUID(org_a))
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_a),
            user_id=org.owner_id,
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="a17-bot",
            encrypted_access_token=encrypt_secret("ghp_a17"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_a),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/a17-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.flush()
        sha = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        dig = f"sha256:{uuid.uuid4().hex}{uuid.uuid4().hex}"
        img = ContainerImage(
            organization_id=uuid.UUID(org_a),
            repository_id=repo.id,
            repository_name=repo.full_name,
            image_name="acme/a17",
            tag=f"sha-{sha}",
            commit_sha=sha,
            digest=dig,
            registry="ghcr.io",
            build_status="verified",
            dockerfile_path="Dockerfile",
            context_path=".",
            platform="linux/amd64",
            canonical_ref=f"ghcr.io/acme/a17@{dig}",
            digest_verified=True,
        )
        env = DeploymentEnvironment(organization_id=uuid.UUID(org_a), name="prod-a17", env_type="production")
        db.add_all([img, env])
        db.flush()
        db.add_all([
            Deployment(organization_id=uuid.UUID(org_a), environment_id=env.id, image_id=img.id, status="succeeded", deployed_by=org.owner_id),
            Deployment(organization_id=uuid.UUID(org_a), environment_id=env.id, image_id=img.id, status="failed", deployed_by=org.owner_id),
        ])
        db.commit()

    real_dora = client.get(f"/api/v1/analytics/dora?org_id={org_a}", headers=hdr_a).json()
    assert real_dora["data_available"] is True
    assert real_dora["sample_sizes"]["deployments"] == 2
    assert real_dora["change_failure_rate_pct"] == 50.0

    # Org B remains isolated
    org_b_dora = client.get(f"/api/v1/analytics/dora?org_id={org_b}", headers=hdr_b).json()
    assert org_b_dora["data_available"] is False

    # 3. FinOps budget + sample_import cost + idle recommendation
    assert client.post(
        f"/api/v1/analytics/finops/budgets?org_id={org_a}",
        json={"name": "eng-monthly", "monthly_limit_usd": 100.0, "alert_threshold_pct": 80.0},
        headers=hdr_a,
    ).status_code == 201
    assert client.post(
        f"/api/v1/analytics/finops/costs?org_id={org_a}",
        json={"provider": "aws", "resource_name": "idle-node-1", "cost_usd": 90.0, "cost_type": "sample_import", "cpu_utilization_pct": 5.0},
        headers=hdr_a,
    ).status_code == 201

    fin = client.get(f"/api/v1/analytics/finops/summary?org_id={org_a}", headers=hdr_a).json()
    assert fin["total_cost_usd"] == 90.0
    assert "sample_import" in fin["cost_types_present"]
    assert len(fin["budget_alerts"]) == 1
    assert len(fin["idle_recommendations"]) == 1
