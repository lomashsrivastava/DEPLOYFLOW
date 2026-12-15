import uuid

from app.database.session import SessionLocal
from app.models.deployment import ContainerImage
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.security.crypto import encrypt_secret


def _register_and_login(client, prefix: str = "sc14"):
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
            github_account_login="sc14-bot",
            encrypted_access_token=encrypt_secret("ghp_sc14"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/sc-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.flush()
        img = ContainerImage(
            organization_id=uuid.UUID(org_id),
            repository_id=repo.id,
            repository_name=repo.full_name,
            image_name="acme/sc-api",
            tag=f"sha-{full_sha}",
            commit_sha=full_sha,
            digest=digest,
            registry="ghcr.io",
            build_status="verified",
            dockerfile_path="Dockerfile",
            context_path=".",
            platform="linux/amd64",
            canonical_ref=f"ghcr.io/acme/sc-api@{digest}",
            digest_verified=True,
            sbom_artifact_path="data/sbom/sc14.spdx.json",
        )
        db.add(img)
        db.commit()
        return str(img.id)


def test_supply_chain_provenance_signer_mismatch_and_enforcement_modes(client):
    hdr_a, org_a = _register_and_login(client, "sc14a")
    hdr_b, org_b = _register_and_login(client, "sc14b")
    img_id = _create_image(org_a)

    # Missing signature & provenance -> block mode returns 409, warn mode returns warned
    warn = client.post(
        f"/api/v1/supply-chain/images/{img_id}/verify-trust?org_id={org_a}",
        json={"require_provenance": True, "require_sbom": True, "enforcement_mode": "warn"},
        headers=hdr_a,
    )
    assert warn.status_code == 200
    assert warn.json()["decision"] == "warned"
    assert len(warn.json()["reasons_json"]) >= 2

    blocked = client.post(
        f"/api/v1/supply-chain/images/{img_id}/verify-trust?org_id={org_a}",
        json={"require_provenance": True, "enforcement_mode": "block"},
        headers=hdr_a,
    )
    assert blocked.status_code == 409

    # Generate SLSA provenance (explicitly labeled SLSA_SIMULATED when cosign absent)
    prov = client.post(
        f"/api/v1/supply-chain/images/{img_id}/provenance?org_id={org_a}",
        json={"builder_identity": "deployflow-buildx"},
        headers=hdr_a,
    )
    assert prov.status_code == 201
    assert prov.json()["provenance_format"] == "slsa-provenance-v1"
    assert prov.json()["verification_status"] == "simulated"

    # Sign image with signer-A -> unexpected signer blocked -> expected signer allowed
    client.post(
        f"/api/v1/security/images/{img_id}/sign?org_id={org_a}",
        json={"signer_identity": "ci-signer@acme.com"},
        headers=hdr_a,
    )
    wrong_signer = client.post(
        f"/api/v1/supply-chain/images/{img_id}/verify-trust?org_id={org_a}",
        json={"expected_signer": "release-bot@acme.com", "enforcement_mode": "block"},
        headers=hdr_a,
    )
    assert wrong_signer.status_code == 409

    ok = client.post(
        f"/api/v1/supply-chain/images/{img_id}/verify-trust?org_id={org_a}",
        json={"expected_signer": "ci-signer@acme.com", "require_provenance": True, "require_sbom": True, "enforcement_mode": "block"},
        headers=hdr_a,
    )
    assert ok.status_code == 200
    assert ok.json()["decision"] == "allowed"

    # Cross-org isolation
    assert client.post(
        f"/api/v1/supply-chain/images/{img_id}/provenance?org_id={org_b}",
        json={},
        headers=hdr_b,
    ).status_code == 404
