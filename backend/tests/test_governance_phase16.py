import uuid


def _register_and_login(client, prefix: str = "gov16"):
    email = f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"})
    tokens = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]
    return hdr, org_id


def test_governance_policies_vault_and_oidc_validation(client):
    hdr_a, org_a = _register_and_login(client, "gv16a")
    hdr_b, org_b = _register_and_login(client, "gv16b")

    # 1. Governance policy block vs warn vs allow
    pol = client.post(
        f"/api/v1/governance/policies?org_id={org_a}",
        json={"name": "prod-opa-rules", "enforcement_mode": "block"},
        headers=hdr_a,
    )
    assert pol.status_code == 201
    pol_id = pol.json()["id"]

    blocked = client.post(
        f"/api/v1/governance/policies/evaluate?org_id={org_a}",
        json={
            "policy_id": pol_id,
            "resource_type": "deployment",
            "resource_id": "dep-1",
            "context": {"privileged": True, "image_ref": "nginx:latest", "has_resource_limits": False},
        },
        headers=hdr_a,
    )
    assert blocked.status_code == 409

    allowed = client.post(
        f"/api/v1/governance/policies/evaluate?org_id={org_a}",
        json={
            "policy_id": pol_id,
            "resource_type": "deployment",
            "resource_id": "dep-2",
            "context": {
                "privileged": False,
                "image_ref": f"ghcr.io/acme/web@sha256:{'a' * 64}",
                "registry": "ghcr.io",
                "has_resource_limits": True,
            },
        },
        headers=hdr_a,
    )
    assert allowed.status_code == 200
    assert allowed.json()["decision"] == "allowed"

    # 2. Vault reference creation & rotation without plaintext secret storage
    vref = client.post(
        f"/api/v1/governance/vault/references?org_id={org_a}",
        json={"name": "db-pass", "vault_path": "secret/data/prod/db"},
        headers=hdr_a,
    )
    assert vref.status_code == 201
    rot = client.post(f"/api/v1/governance/vault/references/{vref.json()['id']}/rotate?org_id={org_a}", headers=hdr_a)
    assert rot.status_code == 200
    assert rot.json()["secret_version"] == 2

    # 3. OIDC PKCE + state/nonce/issuer/audience + owner escalation prevention
    oidc = client.post(
        f"/api/v1/governance/oidc/providers?org_id={org_a}",
        json={
            "name": "okta-sso",
            "issuer_url": "https://example.com",
            "client_id": "cid-1",
            "audience": "deployflow-api",
            "discovery_url": "https://example.org",
            "default_role": "developer",
            "allow_owner_mapping": False,
        },
        headers=hdr_a,
    )
    assert oidc.status_code == 201
    p_id = oidc.json()["id"]

    start = client.post(f"/api/v1/governance/oidc/providers/{p_id}/start?org_id={org_a}", headers=hdr_a).json()
    # Wrong nonce rejected
    bad_nonce = client.post(
        f"/api/v1/governance/oidc/providers/{p_id}/verify?org_id={org_a}",
        json={"state": start["state"], "nonce": "wrong", "issuer": "https://example.com", "audience": "deployflow-api", "subject": "u1"},
        headers=hdr_a,
    )
    assert bad_nonce.status_code == 400

    # Owner escalation rejected
    start2 = client.post(f"/api/v1/governance/oidc/providers/{p_id}/start?org_id={org_a}", headers=hdr_a).json()
    esc = client.post(
        f"/api/v1/governance/oidc/providers/{p_id}/verify?org_id={org_a}",
        json={
            "state": start2["state"],
            "nonce": start2["nonce"],
            "issuer": "https://example.com",
            "audience": "deployflow-api",
            "subject": "u1",
            "requested_role": "owner",
        },
        headers=hdr_a,
    )
    assert esc.status_code == 403

    # Cross-org isolation
    assert client.post(f"/api/v1/governance/oidc/providers/{p_id}/start?org_id={org_b}", headers=hdr_b).status_code == 404
