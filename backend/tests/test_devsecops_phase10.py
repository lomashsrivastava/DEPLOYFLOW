import uuid

from app.database.session import SessionLocal
from app.models.deployment import ContainerImage
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.security.crypto import encrypt_secret


def _register_and_login(client, prefix: str = "sec10"):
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
            github_account_login="sec10-bot",
            encrypted_access_token=encrypt_secret("ghp_sec10"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/sec-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.flush()
        img = ContainerImage(
            organization_id=uuid.UUID(org_id),
            repository_id=repo.id,
            repository_name=repo.full_name,
            image_name="acme/sec-api",
            tag=f"sha-{full_sha}",
            commit_sha=full_sha,
            digest=digest,
            registry="ghcr.io",
            build_status="verified",
            dockerfile_path="Dockerfile",
            context_path=".",
            platform="linux/amd64",
            canonical_ref=f"ghcr.io/acme/sec-api@{digest}",
            digest_verified=True,
        )
        db.add(img)
        db.commit()
        return str(repo.id), str(img.id)


def test_devsecops_scans_policies_exceptions_signing_gates_and_notifications(client):
    _, hdr_a, org_a = _register_and_login(client, "s10a")
    _, hdr_b, org_b = _register_and_login(client, "s10b")
    repo_id, img_id = _create_repo_and_image(org_a)

    # 1. Trivy scan with simulated CVE + secret redaction check on Gitleaks
    trivy_res = client.post(
        f"/api/v1/security/scans?org_id={org_a}",
        json={
            "scanner": "trivy",
            "scan_type": "image",
            "image_id": img_id,
            "simulate_findings": [
                {
                    "cve_id": "CVE-2026-9999",
                    "severity": "critical",
                    "package_name": "openssl",
                    "installed_version": "3.0.1",
                    "fixed_version": "3.0.2",
                    "title": "Critical OpenSSL buffer overflow",
                }
            ],
        },
        headers=hdr_a,
    )
    assert trivy_res.status_code == 201
    assert trivy_res.json()["status"] == "failed"
    assert trivy_res.json()["critical_count"] == 1

    # Re-scanning same image/CVE deduplicates vulnerability record
    trivy_res2 = client.post(
        f"/api/v1/security/scans?org_id={org_a}",
        json={
            "scanner": "trivy",
            "scan_type": "image",
            "image_id": img_id,
            "simulate_findings": [
                {
                    "cve_id": "CVE-2026-9999",
                    "severity": "critical",
                    "package_name": "openssl",
                    "installed_version": "3.0.1",
                    "fixed_version": "3.0.2",
                    "title": "Critical OpenSSL buffer overflow",
                }
            ],
        },
        headers=hdr_a,
    )
    assert trivy_res2.status_code == 201
    vulns = client.get(f"/api/v1/security/vulnerabilities?org_id={org_a}", headers=hdr_a).json()
    assert len([v for v in vulns if v["cve_id"] == "CVE-2026-9999"]) == 1
    vuln_id = vulns[0]["id"]

    # Gitleaks secret redaction + Semgrep + Checkov
    gitleaks = client.post(
        f"/api/v1/security/scans?org_id={org_a}",
        json={
            "scanner": "gitleaks",
            "scan_type": "secrets",
            "simulate_findings": [
                {
                    "cve_id": "SECRET-GHP-1",
                    "severity": "high",
                    "package_name": "config.py",
                    "title": "Leaked token ghp_1234567890abcdefghijklmnopqrstuvwxyz",
                }
            ],
        },
        headers=hdr_a,
    )
    assert gitleaks.status_code == 201
    assert "ghp_1234567890" not in gitleaks.text

    semgrep = client.post(
        f"/api/v1/security/scans?org_id={org_a}",
        json={"scanner": "semgrep", "scan_type": "sast", "simulate_findings": []},
        headers=hdr_a,
    )
    assert semgrep.status_code == 201
    assert semgrep.json()["status"] == "passed"

    checkov = client.post(
        f"/api/v1/security/scans?org_id={org_a}",
        json={"scanner": "checkov", "scan_type": "iac", "simulate_findings": []},
        headers=hdr_a,
    )
    assert checkov.status_code == 201
    assert checkov.json()["status"] == "passed"

    # 2. Blocking Security Policy + Gate evaluation + Release promotion blocking
    prod_env = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "prod-sec10", "env_type": "production", "requires_approval": False},
        headers=hdr_a,
    ).json()

    pol = client.post(
        f"/api/v1/security/policies?org_id={org_a}",
        json={
            "name": "prod-strict",
            "block_critical_vulns": True,
            "max_high_vulns": 2,
            "require_signed_image": True,
            "require_secret_scan": True,
        },
        headers=hdr_a,
    )
    assert pol.status_code == 201
    pol_id = pol.json()["id"]

    gate_blocked = client.post(
        f"/api/v1/security/gates/evaluate?org_id={org_a}",
        json={"environment_id": prod_env["id"], "image_id": img_id},
        headers=hdr_a,
    ).json()
    assert gate_blocked["passed"] is False
    assert len(gate_blocked["reasons"]) == 2

    # Release promotion blocked by security gate
    rel = client.post(
        f"/api/v1/releases?org_id={org_a}",
        json={"repository_id": repo_id, "image_id": img_id, "version_tag": "v10.0.0"},
        headers=hdr_a,
    ).json()
    promo_blocked = client.post(
        f"/api/v1/releases/{rel['id']}/promote?org_id={org_a}",
        json={"target_environment_id": prod_env["id"]},
        headers=hdr_a,
    )
    assert promo_blocked.status_code == 409

    # 3. Sign image + create temporary exception -> gate & promotion pass
    sig = client.post(
        f"/api/v1/security/images/{img_id}/sign?org_id={org_a}",
        json={"signer_identity": "cosign-oidc"},
        headers=hdr_a,
    )
    assert sig.status_code == 201
    assert sig.json()["verified"] is True

    exc = client.post(
        f"/api/v1/security/exceptions?org_id={org_a}",
        json={
            "policy_id": pol_id,
            "scope_type": "image",
            "scope_id": img_id,
            "reason": "Mitigated at WAF; patch scheduled",
            "expires_in_days": 7,
        },
        headers=hdr_a,
    )
    assert exc.status_code == 201

    gate_ok = client.post(
        f"/api/v1/security/gates/evaluate?org_id={org_a}",
        json={"environment_id": prod_env["id"], "image_id": img_id},
        headers=hdr_a,
    ).json()
    assert gate_ok["passed"] is True
    assert "prod-strict" in gate_ok["applied_exceptions"]

    promo_ok = client.post(
        f"/api/v1/releases/{rel['id']}/promote?org_id={org_a}",
        json={"target_environment_id": prod_env["id"]},
        headers=hdr_a,
    )
    assert promo_ok.status_code == 200
    assert promo_ok.json()["status"] == "succeeded"

    # 4. Notifications + cooldown deduplication
    pref = client.put(
        f"/api/v1/security/notification-preferences?org_id={org_a}",
        json={
            "channel": "slack",
            "min_severity": "warning",
            "cooldown_seconds": 900,
            "is_enabled": True,
        },
        headers=hdr_a,
    )
    assert pref.status_code == 200

    n1 = client.post(
        f"/api/v1/security/notifications?org_id={org_a}",
        json={"channel": "slack", "event_type": "security_alert", "recipient": "#sec-alerts", "dedup_key": "k1"},
        headers=hdr_a,
    )
    assert n1.status_code == 201
    assert n1.json()["status"] == "sent"

    n2 = client.post(
        f"/api/v1/security/notifications?org_id={org_a}",
        json={"channel": "slack", "event_type": "security_alert", "recipient": "#sec-alerts", "dedup_key": "k1"},
        headers=hdr_a,
    )
    assert n2.status_code == 201
    assert n2.json()["status"] == "deduplicated"

    # 5. Dashboard & cross-org isolation
    dash = client.get(f"/api/v1/security/dashboard?org_id={org_a}", headers=hdr_a)
    assert dash.status_code == 200
    assert dash.json()["total_scans"] >= 5
    assert dash.json()["signed_images"] >= 1

    assert (
        client.patch(
            f"/api/v1/security/vulnerabilities/{vuln_id}?org_id={org_b}",
            json={"resolution_status": "fixed"},
            headers=hdr_b,
        ).status_code
        == 404
    )


def test_security_gate_blocks_deployments_and_k8s_and_capabilities_endpoint(client):
    _, hdr_a, org_a = _register_and_login(client, "gate10")
    _, img_id = _create_repo_and_image(org_a)

    # Capabilities endpoint reports simulated/unavailable vs real
    caps = client.get(f"/api/v1/security/capabilities?org_id={org_a}", headers=hdr_a)
    assert caps.status_code == 200
    names = {c["name"] for c in caps.json()}
    assert {"trivy", "gitleaks", "semgrep", "checkov", "cosign", "terraform", "helm", "slack", "smtp"}.issubset(names)

    # Create blocking policy requiring signed image + 0 critical CVEs
    pol = client.post(
        f"/api/v1/security/policies?org_id={org_a}",
        json={"name": "global-block", "block_critical_vulns": True, "require_signed_image": True},
        headers=hdr_a,
    )
    assert pol.status_code == 201

    env = client.post(
        f"/api/v1/environments?org_id={org_a}",
        json={"name": "staging-gate10", "env_type": "staging", "requires_approval": False},
        headers=hdr_a,
    ).json()
    tgt = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={"environment_id": env["id"], "name": "sandbox-gate10", "target_type": "mock_sandbox"},
        headers=hdr_a,
    ).json()

    # Standard deployment blocked by unsigned image
    dep_blocked = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={"environment_id": env["id"], "image_id": img_id, "target_ids": [tgt["id"]]},
        headers=hdr_a,
    )
    assert dep_blocked.status_code == 409

    # K8s multi-cluster deployment blocked by unsigned image
    cluster = client.post(
        f"/api/v1/k8s/clusters?org_id={org_a}",
        json={
            "name": "k8s-gate10",
            "provider": "eks",
            "api_server_url": "https://example.com",
            "credentials": "tok",
            "allowed_namespaces": ["prod"],
        },
        headers=hdr_a,
    ).json()
    k8s_blocked = client.post(
        f"/api/v1/k8s/deployments?org_id={org_a}",
        json={"cluster_ids": [cluster["id"]], "image_id": img_id, "namespace": "prod", "workload_name": "api"},
        headers=hdr_a,
    )
    assert k8s_blocked.status_code == 409

    # Sign image -> both standard deployment and K8s deployment now succeed
    assert (
        client.post(
            f"/api/v1/security/images/{img_id}/sign?org_id={org_a}",
            json={"signer_identity": "cosign-oidc"},
            headers=hdr_a,
        ).status_code
        == 201
    )
    dep_ok = client.post(
        f"/api/v1/deployments?org_id={org_a}",
        json={"environment_id": env["id"], "image_id": img_id, "target_ids": [tgt["id"]]},
        headers=hdr_a,
    )
    assert dep_ok.status_code == 201
    k8s_ok = client.post(
        f"/api/v1/k8s/deployments?org_id={org_a}",
        json={"cluster_ids": [cluster["id"]], "image_id": img_id, "namespace": "prod", "workload_name": "api"},
        headers=hdr_a,
    )
    assert k8s_ok.status_code == 201
