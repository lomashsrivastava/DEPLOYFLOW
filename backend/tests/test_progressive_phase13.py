import uuid

from app.database.session import SessionLocal
from app.models.deployment import ContainerImage
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.security.crypto import encrypt_secret


def _register_and_login(client, prefix: str = "prog13"):
    email = f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"})
    tokens = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]
    return hdr, org_id


def _create_image(org_id: str) -> str:
    full_sha = uuid.uuid4().hex + uuid.uuid4().hex[:8]
    digest = f"sha256:{uuid.uuid4().hex}{uuid.uuid4().hex}"
    with SessionLocal() as db:
        org = db.get(Organization, uuid.UUID(org_id))
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=org.owner_id,
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="prog-bot",
            encrypted_access_token=encrypt_secret("ghp_prog13"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/prog-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.flush()
        img = ContainerImage(
            organization_id=uuid.UUID(org_id),
            repository_id=repo.id,
            repository_name=repo.full_name,
            image_name="acme/prog-api",
            tag=f"sha-{full_sha}",
            commit_sha=full_sha,
            digest=digest,
            registry="ghcr.io",
            build_status="verified",
            dockerfile_path="Dockerfile",
            context_path=".",
            platform="linux/amd64",
            canonical_ref=f"ghcr.io/acme/prog-api@{digest}",
            digest_verified=True,
        )
        db.add(img)
        db.commit()
        return str(img.id)


def test_progressive_canary_blue_green_missing_telemetry_and_rollback(client):
    hdr_a, org_a = _register_and_login(client, "p13a")
    hdr_b, org_b = _register_and_login(client, "p13b")
    img_id = _create_image(org_a)
    env = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "prod-p13", "env_type": "production", "requires_approval": False},
        headers=hdr_a,
    ).json()

    # Canary with custom steps
    canary = client.post(
        f"/api/v1/progressive/deployments?org_id={org_a}",
        json={"environment_id": env["id"], "image_id": img_id, "strategy": "canary", "steps": [10, 50, 100]},
        headers=hdr_a,
    )
    assert canary.status_code == 201
    c_id = canary.json()["id"]
    assert canary.json()["traffic_percentage"] == 10

    # Missing telemetry -> evaluation_status=unknown -> promotion blocked
    ev_missing = client.post(
        f"/api/v1/progressive/deployments/{c_id}/evaluate-health?org_id={org_a}",
        json={},
        headers=hdr_a,
    )
    assert ev_missing.status_code == 200
    assert ev_missing.json()["evaluation_status"] == "unknown"
    assert client.post(f"/api/v1/progressive/deployments/{c_id}/promote?org_id={org_a}", json={}, headers=hdr_a).status_code == 409

    # Healthy telemetry -> promote step 10% -> 50%
    ev_ok = client.post(
        f"/api/v1/progressive/deployments/{c_id}/evaluate-health?org_id={org_a}",
        json={"availability_pct": 99.9, "error_rate_pct": 0.1, "latency_p95_ms": 120.0},
        headers=hdr_a,
    )
    assert ev_ok.json()["evaluation_status"] == "passed"
    p1 = client.post(
        f"/api/v1/progressive/deployments/{c_id}/promote?org_id={org_a}",
        json={"idempotency_key": "step-2"},
        headers=hdr_a,
    )
    assert p1.status_code == 200
    assert p1.json()["traffic_percentage"] == 50

    # Pause blocks promotion
    assert client.post(f"/api/v1/progressive/deployments/{c_id}/pause?org_id={org_a}", headers=hdr_a).json()["promotion_status"] == "paused"
    assert client.post(f"/api/v1/progressive/deployments/{c_id}/promote?org_id={org_a}", json={}, headers=hdr_a).status_code == 409
    assert client.post(f"/api/v1/progressive/deployments/{c_id}/resume?org_id={org_a}", headers=hdr_a).json()["promotion_status"] == "in_progress"

    # Blue-green rollback idempotency
    bg = client.post(
        f"/api/v1/progressive/deployments?org_id={org_a}",
        json={"environment_id": env["id"], "image_id": img_id, "strategy": "blue_green"},
        headers=hdr_a,
    ).json()
    rb1 = client.post(
        f"/api/v1/progressive/deployments/{bg['id']}/rollback?org_id={org_a}",
        json={"reason": "High 5xx on green slot", "idempotency_key": "rb-bg-1"},
        headers=hdr_a,
    )
    assert rb1.status_code == 200
    assert rb1.json()["promotion_status"] == "rolled_back"
    assert rb1.json()["traffic_percentage"] == 0

    # Cross-org isolation
    assert client.get(f"/api/v1/progressive/deployments/{c_id}?org_id={org_b}", headers=hdr_b).status_code == 404
