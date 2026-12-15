import base64
import json
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

from app.database.session import SessionLocal
from app.models.deployment import ContainerImage
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.security.crypto import encrypt_secret
from app.workers.tasks import (
    _BEAT_HB_KEY,
    _LOCK_KEY,
    _WORKER_HB_KEY,
    _redis_client,
    cleanup_expired_previews_task,
    get_celery_operational_health,
)


def _reg_login(client, prefix: str):
    email = f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "full_name": prefix, "password": "Password123!"})
    tokens = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]
    return hdr, org_id


def test_governance_boundary_enforcement_across_release_and_deployment(client):
    hdr_a, org_a = _reg_login(client, "govbnd_a")
    hdr_b, org_b = _reg_login(client, "govbnd_b")

    with SessionLocal() as db:
        org = db.get(Organization, uuid.UUID(org_a))
        integ = GitHubIntegration(
            organization_id=org.id,
            user_id=org.owner_id,
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="gov-bot",
            encrypted_access_token=encrypt_secret("ghp_gov"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=org.id,
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/gov-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.flush()
        sha = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        dig = f"sha256:{uuid.uuid4().hex}{uuid.uuid4().hex}"
        img = ContainerImage(
            organization_id=org.id,
            repository_id=repo.id,
            repository_name=repo.full_name,
            image_name="acme/gov",
            tag=f"sha-{sha}",
            commit_sha=sha,
            digest=dig,
            registry="ghcr.io",
            build_status="verified",
            dockerfile_path="Dockerfile",
            context_path=".",
            platform="linux/amd64",
            canonical_ref=f"ghcr.io/acme/gov@{dig}",
            digest_verified=True,
        )
        db.add(img)
        db.commit()
        img_id = str(img.id)

    env = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "prod-gov", "env_type": "production", "requires_approval": False},
        headers=hdr_a,
    ).json()
    tgt = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={"environment_id": env["id"], "name": "mock-tgt", "target_type": "mock_sandbox", "config": {}},
        headers=hdr_a,
    ).json()

    pol = client.post(
        f"/api/v1/governance/policies?org_id={org_a}",
        json={"name": "prod-sbom-required", "enforcement_mode": "block", "rules_json": {"require_sbom_prod": True}},
        headers=hdr_a,
    )
    assert pol.status_code == 201

    dep_blocked = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={"environment_id": env["id"], "image_id": img_id, "target_ids": [tgt["id"]]},
        headers=hdr_a,
    )
    assert dep_blocked.status_code == 409
    assert "Governance policy blocked deployment" in dep_blocked.json()["detail"]

    decisions = client.get(f"/api/v1/governance/decisions?org_id={org_a}", headers=hdr_a).json()
    assert any(d["decision"] == "blocked" for d in decisions)
    assert len(client.get(f"/api/v1/governance/policies?org_id={org_b}", headers=hdr_b).json()) == 0


def test_oidc_pkce_and_jwks_signature_verification(client):
    hdr_a, org_a = _reg_login(client, "oidc_jwks")
    prov = client.post(
        f"/api/v1/governance/oidc/providers?org_id={org_a}",
        json={
            "name": "auth0-jwks",
            "issuer_url": "https://example.com",
            "client_id": "cid-jwks",
            "audience": "deployflow-api",
            "discovery_url": "https://example.org",
            "default_role": "developer",
            "allow_owner_mapping": False,
        },
        headers=hdr_a,
    ).json()
    pid = prov["id"]

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk_dict = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk_dict["kid"] = "k1"
    jwks = {"keys": [jwk_dict]}

    start = client.post(f"/api/v1/governance/oidc/providers/{pid}/start?org_id={org_a}", headers=hdr_a).json()
    now = datetime.now(timezone.utc)
    id_token = jwt.encode(
        {
            "iss": "https://example.com",
            "aud": "deployflow-api",
            "sub": "oidc-user-42",
            "nonce": start["nonce"],
            "azp": "cid-jwks",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "k1"},
    )

    ok = client.post(
        f"/api/v1/governance/oidc/providers/{pid}/verify?org_id={org_a}",
        json={
            "state": start["state"],
            "nonce": start["nonce"],
            "issuer": "https://example.com",
            "audience": "deployflow-api",
            "subject": "oidc-user-42",
            "id_token": id_token,
            "jwks_json": jwks,
        },
        headers=hdr_a,
    )
    assert ok.status_code == 200
    assert ok.json()["execution_mode"] == "jwks_verified_fixture"

    replay = client.post(
        f"/api/v1/governance/oidc/providers/{pid}/verify?org_id={org_a}",
        json={
            "state": start["state"],
            "nonce": start["nonce"],
            "issuer": "https://example.com",
            "audience": "deployflow-api",
            "subject": "oidc-user-42",
        },
        headers=hdr_a,
    )
    assert replay.status_code == 400

    start2 = client.post(f"/api/v1/governance/oidc/providers/{pid}/start?org_id={org_a}", headers=hdr_a).json()
    unsigned = (
        base64.urlsafe_b64encode(b'{"alg":"none"}').rstrip(b"=").decode()
        + "."
        + base64.urlsafe_b64encode(
            json.dumps({"iss": "https://example.com", "aud": "deployflow-api", "sub": "x", "nonce": start2["nonce"]}).encode()
        ).rstrip(b"=").decode()
        + "."
    )
    bad_alg = client.post(
        f"/api/v1/governance/oidc/providers/{pid}/verify?org_id={org_a}",
        json={
            "state": start2["state"],
            "nonce": start2["nonce"],
            "issuer": "https://example.com",
            "audience": "deployflow-api",
            "subject": "x",
            "id_token": unsigned,
            "jwks_json": jwks,
        },
        headers=hdr_a,
    )
    assert bad_alg.status_code == 400


def test_celery_operational_health_states_and_idempotent_lock():
    r = _redis_client()
    r.delete(_WORKER_HB_KEY, _BEAT_HB_KEY, _LOCK_KEY)

    h1 = get_celery_operational_health()
    assert h1["schedule_registered"] is True
    assert h1["scheduler_status"] == "configured"
    assert h1["worker_status"] == "unavailable"

    old_ts = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    r.set(_BEAT_HB_KEY, json.dumps({"timestamp": old_ts}), ex=60)
    h2 = get_celery_operational_health()
    assert h2["scheduler_status"] == "stale"

    r.set(_LOCK_KEY, "1", ex=30)
    try:
        res = cleanup_expired_previews_task()
        assert res.get("skipped") == "lock_held"
    finally:
        r.delete(_WORKER_HB_KEY, _BEAT_HB_KEY, _LOCK_KEY)


def test_catalog_3_node_cycle_and_repo_ownership(client):
    hdr_a, org_a = _reg_login(client, "cat3a")
    hdr_b, org_b = _reg_login(client, "cat3b")

    bad_repo = client.post(
        f"/api/v1/catalog/services?org_id={org_a}",
        json={
            "name": "svc-bad-repo",
            "repository_id": str(uuid.uuid4()),
            "team_owner": "t",
            "technical_owner": "o",
            "language": "python",
            "framework": "fastapi",
        },
        headers=hdr_a,
    )
    assert bad_repo.status_code == 404

    ids = []
    for n in ("svc-a", "svc-b", "svc-c"):
        res = client.post(
            f"/api/v1/catalog/services?org_id={org_a}",
            json={"name": f"{n}-{uuid.uuid4().hex[:5]}", "team_owner": "t", "technical_owner": "o", "language": "python", "framework": "fastapi"},
            headers=hdr_a,
        )
        assert res.status_code == 201
        ids.append(res.json()["id"])

    assert client.post(f"/api/v1/catalog/dependencies?org_id={org_a}", json={"service_id": ids[0], "depends_on_service_id": ids[1]}, headers=hdr_a).status_code == 201
    assert client.post(f"/api/v1/catalog/dependencies?org_id={org_a}", json={"service_id": ids[1], "depends_on_service_id": ids[2]}, headers=hdr_a).status_code == 201
    assert client.post(f"/api/v1/catalog/dependencies?org_id={org_a}", json={"service_id": ids[2], "depends_on_service_id": ids[0]}, headers=hdr_a).status_code == 422
    assert len(client.get(f"/api/v1/catalog/services?org_id={org_b}", headers=hdr_b).json()) == 0
