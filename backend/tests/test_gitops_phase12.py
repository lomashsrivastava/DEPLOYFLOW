import uuid

from app.database.session import SessionLocal
from app.models.deployment import ContainerImage
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.security.crypto import encrypt_secret


def _register_and_login(client, prefix: str = "gitops12"):
    email = f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"})
    tokens = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]
    return hdr, org_id


def _create_repo_and_image(org_id: str) -> tuple[str, str, str]:
    full_sha = uuid.uuid4().hex + uuid.uuid4().hex[:8]
    digest = f"sha256:{uuid.uuid4().hex}{uuid.uuid4().hex}"
    with SessionLocal() as db:
        org = db.get(Organization, uuid.UUID(org_id))
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=org.owner_id,
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="gitops-bot",
            encrypted_access_token=encrypt_secret("ghp_gitops12"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/gitops-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.flush()
        img = ContainerImage(
            organization_id=uuid.UUID(org_id),
            repository_id=repo.id,
            repository_name=repo.full_name,
            image_name="acme/gitops-web",
            tag=f"sha-{full_sha}",
            commit_sha=full_sha,
            digest=digest,
            registry="ghcr.io",
            build_status="verified",
            dockerfile_path="Dockerfile",
            context_path=".",
            platform="linux/amd64",
            canonical_ref=f"ghcr.io/acme/gitops-web@{digest}",
            digest_verified=True,
        )
        db.add(img)
        db.commit()
        return str(repo.id), str(img.id), full_sha


def test_gitops_path_validation_drift_detection_security_gate_and_reconcile(client):
    hdr_a, org_a = _register_and_login(client, "g12a")
    hdr_b, org_b = _register_and_login(client, "g12b")
    repo_id, img_id, full_sha = _create_repo_and_image(org_a)

    env = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "prod-g12", "env_type": "production", "requires_approval": True},
        headers=hdr_a,
    ).json()
    pol = client.post(
        f"/api/v1/gitops/policies?org_id={org_a}",
        json={"name": "manual-prod", "reconciliation_mode": "manual", "require_approval": True, "block_on_security_gate": True},
        headers=hdr_a,
    ).json()

    # Path traversal rejected
    bad_app = client.post(
        f"/api/v1/gitops/applications?org_id={org_a}",
        json={
            "name": "bad-app",
            "repository_id": repo_id,
            "path": "../secrets",
            "environment_id": env["id"],
            "policy_id": pol["id"],
        },
        headers=hdr_a,
    )
    assert bad_app.status_code == 422

    app_row = client.post(
        f"/api/v1/gitops/applications?org_id={org_a}",
        json={
            "name": "web-gitops",
            "repository_id": repo_id,
            "path": "deploy/prod",
            "environment_id": env["id"],
            "policy_id": pol["id"],
            "desired_image_id": img_id,
            "desired_replicas": 3,
        },
        headers=hdr_a,
    ).json()
    app_id = app_row["id"]

    # Sync detects missing + unexpected resource drift
    manifest = "kind: Deployment\nmetadata:\n  name: web\n  namespace: prod\nspec:\n  replicas: 3\n"
    sync = client.post(
        f"/api/v1/gitops/applications/{app_id}/sync?org_id={org_a}",
        json={
            "commit_sha": full_sha,
            "desired_manifest_yaml": manifest,
            "observed_resources": [{"kind": "Service", "name": "rogue-svc"}],
            "idempotency_key": "sync-1",
        },
        headers=hdr_a,
    )
    assert sync.status_code == 201
    drifts = client.get(f"/api/v1/gitops/applications/{app_id}/drift?org_id={org_a}", headers=hdr_a).json()
    assert {d["drift_type"] for d in drifts} >= {"missing", "unexpected"}

    # Preview reconciliation
    prev = client.post(
        f"/api/v1/gitops/applications/{app_id}/reconcile?org_id={org_a}",
        json={"preview_only": True},
        headers=hdr_a,
    )
    assert prev.status_code == 200
    assert prev.json()["status"] == "preview"

    # Security gate blocks reconciliation when policy requires signed image
    client.post(
        f"/api/v1/security/policies?org_id={org_a}",
        json={"name": "gitops-sign-req", "require_signed_image": True},
        headers=hdr_a,
    )
    blocked = client.post(
        f"/api/v1/gitops/applications/{app_id}/reconcile?org_id={org_a}",
        json={"approve": True},
        headers=hdr_a,
    )
    assert blocked.status_code == 409

    # Sign image -> reconciliation succeeds & clears drift
    client.post(f"/api/v1/security/images/{img_id}/sign?org_id={org_a}", json={"signer_identity": "cosign"}, headers=hdr_a)
    ok = client.post(
        f"/api/v1/gitops/applications/{app_id}/reconcile?org_id={org_a}",
        json={"approve": True, "idempotency_key": "rec-1"},
        headers=hdr_a,
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "succeeded"

    # Cross-org isolation
    assert client.get(f"/api/v1/gitops/applications/{app_id}?org_id={org_b}", headers=hdr_b).status_code == 404
