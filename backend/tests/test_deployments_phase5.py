import uuid
from datetime import datetime, timedelta, timezone

from app.database.session import SessionLocal
from app.models.deployment import ContainerImage, Deployment
from app.models.github import GitHubIntegration, Repository
from app.models.identity import OrganizationMember
from app.security.crypto import encrypt_secret


def _unique_email(prefix: str = "dep5") -> str:
    return f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"


def _register_and_login(client, prefix: str = "dep5"):
    email = _unique_email(prefix)
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"},
    ).json()
    tokens = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    orgs = client.get("/api/v1/organizations", headers=hdr).json()
    org_id = orgs[0]["id"]
    return reg, hdr, org_id


def _add_org_member(org_id: str, user_id: str, role: str):
    with SessionLocal() as db:
        db.add(
            OrganizationMember(
                organization_id=uuid.UUID(org_id),
                user_id=uuid.UUID(user_id),
                role=role,
            )
        )
        db.commit()


def _create_test_image(
    org_id: str,
    user_id: str,
    *,
    tag: str | None = None,
    digest: str | None = None,
    digest_verified: bool = True,
    build_status: str = "verified",
) -> str:
    full_sha = uuid.uuid4().hex + uuid.uuid4().hex[:8]
    use_tag = tag or f"sha-{full_sha}"
    use_digest = digest or f"sha256:{uuid.uuid4().hex}{uuid.uuid4().hex}"
    with SessionLocal() as db:
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=uuid.UUID(user_id),
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="dep5-bot",
            encrypted_access_token=encrypt_secret("ghp_dep5_token"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/service-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.flush()
        img = ContainerImage(
            organization_id=uuid.UUID(org_id),
            repository_id=repo.id,
            repository_name=repo.full_name,
            image_name="acme/service",
            tag=use_tag,
            commit_sha=full_sha,
            digest=use_digest,
            registry="ghcr.io",
            build_status=build_status,
            dockerfile_path="Dockerfile",
            context_path=".",
            platform="linux/amd64",
            canonical_ref=f"ghcr.io/acme/service@{use_digest}",
            digest_verified=digest_verified,
        )
        db.add(img)
        db.commit()
        return str(img.id)


def test_environment_crud_uniqueness_isolation_and_archive(client):
    _, hdr_a, org_a = _register_and_login(client, "enva")
    _, hdr_b, org_b = _register_and_login(client, "envb")

    res = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "staging-eu", "env_type": "staging", "max_concurrent_deployments": 2},
        headers=hdr_a,
    )
    assert res.status_code == 201
    env_id = res.json()["id"]
    assert res.json()["requires_approval"] is False

    dup = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "staging-eu", "env_type": "staging"},
        headers=hdr_a,
    )
    assert dup.status_code == 409

    cross = client.get(f"/api/v1/environments/{env_id}?org_id={org_b}", headers=hdr_b)
    assert cross.status_code == 404

    arch = client.post(f"/api/v1/environments/{env_id}/archive?org_id={org_a}", headers=hdr_a)
    assert arch.status_code == 200
    assert arch.json()["is_archived"] is True


def test_target_registration_ssrf_validation_and_rbac(client):
    user_a, hdr_a, org_a = _register_and_login(client, "tgta")
    viewer, viewer_hdr, _ = _register_and_login(client, "tgtv")
    _add_org_member(org_a, viewer["id"], "viewer")
    _, hdr_b, org_b = _register_and_login(client, "tgtb")

    env_id = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "dev-targets", "env_type": "development"},
        headers=hdr_a,
    ).json()["id"]

    v_res = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={"environment_id": env_id, "name": "viewer-tgt", "target_type": "mock_sandbox"},
        headers=viewer_hdr,
    )
    assert v_res.status_code == 403

    ssrf = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={
            "environment_id": env_id,
            "name": "bad-ssrf",
            "target_type": "remote_agent",
            "config_json": {"endpoint_url": "http://127.0.0.1:8080/deploy"},
        },
        headers=hdr_a,
    )
    assert ssrf.status_code == 422

    tgt = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={"environment_id": env_id, "name": "sandbox-1", "target_type": "mock_sandbox"},
        headers=hdr_a,
    )
    assert tgt.status_code == 201
    tgt_id = tgt.json()["id"]

    val = client.post(f"/api/v1/targets/{tgt_id}/validate?org_id={org_a}", headers=hdr_a)
    assert val.status_code == 200
    assert val.json()["connection_status"] == "connected"

    cross = client.post(f"/api/v1/targets/{tgt_id}/validate?org_id={org_b}", headers=hdr_b)
    assert cross.status_code == 404


def test_secrets_encryption_metadata_and_log_redaction(client):
    user_a, hdr_a, org_a = _register_and_login(client, "seca")
    img_id = _create_test_image(org_a, user_a["id"])

    env_id = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "dev-secrets", "env_type": "development"},
        headers=hdr_a,
    ).json()["id"]

    secret_plaintext = "super-sensitive-db-password-98765"
    up = client.put(
        f"/api/v1/environments/{env_id}/secrets?org_id={org_a}",
        json={"key_name": "DB_PASSWORD", "secret_value": secret_plaintext},
        headers=hdr_a,
    )
    assert up.status_code == 200
    assert secret_plaintext not in str(up.json())
    assert up.json()["masked_preview"] == "••••••••"

    listed = client.get(f"/api/v1/environments/{env_id}/secrets?org_id={org_a}", headers=hdr_a)
    assert listed.status_code == 200
    assert secret_plaintext not in listed.text

    tgt_id = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={
            "environment_id": env_id,
            "name": "sandbox-log",
            "target_type": "mock_sandbox",
            "config_json": {"note": f"leaked:{secret_plaintext}"},
        },
        headers=hdr_a,
    ).json()["id"]

    dep = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={"environment_id": env_id, "image_id": img_id, "target_ids": [tgt_id], "rollout_strategy": "single"},
        headers=hdr_a,
    )
    assert dep.status_code == 201
    logs = client.get(f"/api/v1/deployments/{dep.json()['id']}/logs?org_id={org_a}", headers=hdr_a)
    assert logs.status_code == 200
    assert secret_plaintext not in logs.text


def test_digest_enforcement_and_archived_env_rejection(client):
    user_a, hdr_a, org_a = _register_and_login(client, "diga")
    env_id = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "dev-digest", "env_type": "development"},
        headers=hdr_a,
    ).json()["id"]
    tgt_id = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={"environment_id": env_id, "name": "tgt-dig", "target_type": "mock_sandbox"},
        headers=hdr_a,
    ).json()["id"]

    mutable_img_id = _create_test_image(org_a, user_a["id"], tag="latest", digest_verified=True)
    bad_tag = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={"environment_id": env_id, "image_id": mutable_img_id, "target_ids": [tgt_id]},
        headers=hdr_a,
    )
    assert bad_tag.status_code == 422

    unverified_img_id = _create_test_image(org_a, user_a["id"], digest_verified=False)
    bad_dig = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={"environment_id": env_id, "image_id": unverified_img_id, "target_ids": [tgt_id]},
        headers=hdr_a,
    )
    assert bad_dig.status_code == 422

    client.post(f"/api/v1/environments/{env_id}/archive?org_id={org_a}", headers=hdr_a)
    good_img_id = _create_test_image(org_a, user_a["id"], digest_verified=True)
    arch_dep = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={"environment_id": env_id, "image_id": good_img_id, "target_ids": [tgt_id]},
        headers=hdr_a,
    )
    assert arch_dep.status_code == 400


def test_production_approval_self_approval_expiry_and_replay(client):
    owner, owner_hdr, org_a = _register_and_login(client, "prdo")
    admin2, admin2_hdr, _ = _register_and_login(client, "prda")
    _add_org_member(org_a, admin2["id"], "admin")

    img_id = _create_test_image(org_a, owner["id"], digest_verified=True)
    prod_env_id = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "production", "env_type": "production"},
        headers=owner_hdr,
    ).json()["id"]
    tgt_id = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={"environment_id": prod_env_id, "name": "prod-tgt", "target_type": "mock_sandbox"},
        headers=owner_hdr,
    ).json()["id"]

    dep = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={"environment_id": prod_env_id, "image_id": img_id, "target_ids": [tgt_id], "rollout_strategy": "single"},
        headers=owner_hdr,
    )
    assert dep.status_code == 201
    dep_id = dep.json()["id"]
    assert dep.json()["status"] == "pending_approval"

    self_app = client.post(
        f"/api/v1/deployments/{dep_id}/approve?org_id={org_a}",
        json={"comment": "self"},
        headers=owner_hdr,
    )
    assert self_app.status_code == 403

    ok_app = client.post(
        f"/api/v1/deployments/{dep_id}/approve?org_id={org_a}",
        json={"comment": "LGTM"},
        headers=admin2_hdr,
    )
    assert ok_app.status_code == 200
    assert ok_app.json()["status"] == "succeeded"

    replay = client.post(
        f"/api/v1/deployments/{dep_id}/approve?org_id={org_a}",
        json={"comment": "again"},
        headers=admin2_hdr,
    )
    assert replay.status_code == 409

    dep2_id = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={"environment_id": prod_env_id, "image_id": img_id, "target_ids": [tgt_id]},
        headers=owner_hdr,
    ).json()["id"]
    with SessionLocal() as db:
        row = db.query(Deployment).filter(Deployment.id == uuid.UUID(dep2_id)).first()
        row.approval_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    exp_res = client.post(
        f"/api/v1/deployments/{dep2_id}/approve?org_id={org_a}",
        json={"comment": "late"},
        headers=admin2_hdr,
    )
    assert exp_res.status_code == 409

    dep3_id = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={"environment_id": prod_env_id, "image_id": img_id, "target_ids": [tgt_id]},
        headers=owner_hdr,
    ).json()["id"]
    can_res = client.post(f"/api/v1/deployments/{dep3_id}/cancel?org_id={org_a}", headers=owner_hdr)
    assert can_res.status_code == 200
    assert can_res.json()["status"] == "cancelled"

    post_cancel_app = client.post(
        f"/api/v1/deployments/{dep3_id}/approve?org_id={org_a}",
        json={"comment": "after cancel"},
        headers=admin2_hdr,
    )
    assert post_cancel_app.status_code == 409


def test_multi_target_partial_failure_idempotency_retry_and_audit(client, monkeypatch):
    from app.services.target_adapter_service import MockSandboxAdapter

    orig_deploy = MockSandboxAdapter.deploy

    def _selective_deploy(self, *, target, canonical_image_ref, env_vars, secrets):
        if target.name == "node-2-fail":
            return {"succeeded": False, "logs": "[mock_sandbox] Simulated target failure", "error_summary": "simulated failure"}
        return orig_deploy(self, target=target, canonical_image_ref=canonical_image_ref, env_vars=env_vars, secrets=secrets)

    monkeypatch.setattr(MockSandboxAdapter, "deploy", _selective_deploy)
    user_a, hdr_a, org_a = _register_and_login(client, "mult")
    _, hdr_b, org_b = _register_and_login(client, "mulb")
    img_id = _create_test_image(org_a, user_a["id"], digest_verified=True)

    env_id = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "staging-multi", "env_type": "staging"},
        headers=hdr_a,
    ).json()["id"]

    t1 = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={"environment_id": env_id, "name": "node-1", "target_type": "mock_sandbox"},
        headers=hdr_a,
    ).json()["id"]
    t2 = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={"environment_id": env_id, "name": "node-2-fail", "target_type": "mock_sandbox"},
        headers=hdr_a,
    ).json()["id"]

    idem_key = f"idem-{uuid.uuid4().hex[:12]}"
    dep1 = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={
            "environment_id": env_id,
            "image_id": img_id,
            "target_ids": [t1, t2],
            "rollout_strategy": "bounded_parallel",
            "idempotency_key": idem_key,
        },
        headers=hdr_a,
    )
    assert dep1.status_code == 201
    assert dep1.json()["status"] == "partially_succeeded"

    dep1_dup = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={
            "environment_id": env_id,
            "image_id": img_id,
            "target_ids": [t1, t2],
            "rollout_strategy": "bounded_parallel",
            "idempotency_key": idem_key,
        },
        headers=hdr_a,
    )
    assert dep1_dup.status_code == 201
    assert dep1_dup.json()["id"] == dep1.json()["id"]

    retried = client.post(
        f"/api/v1/deployments/{dep1.json()['id']}/retry?org_id={org_a}",
        headers=hdr_a,
    )
    assert retried.status_code == 200
    assert retried.json()["id"] != dep1.json()["id"]

    cross = client.get(
        f"/api/v1/deployments/{dep1.json()['id']}?org_id={org_b}",
        headers=hdr_b,
    )
    assert cross.status_code == 404

    audits = client.get(f"/api/v1/organizations/{org_a}/audit-events", headers=hdr_a)
    assert audits.status_code == 200
    actions = {item["action"] for item in audits.json()}
    assert "environment.created" in actions
    assert "deployment.created" in actions
