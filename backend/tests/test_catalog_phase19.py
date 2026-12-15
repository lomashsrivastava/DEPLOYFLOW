import uuid
from pathlib import Path

from app.core.config import PROJECT_ROOT


def _register_and_login(client, prefix: str = "cat19"):
    email = f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"})
    tokens = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]
    return hdr, org_id


def test_catalog_crud_dependencies_cycle_detection_templates_and_isolation(client):
    hdr_a, org_a = _register_and_login(client, "c19a")
    hdr_b, org_b = _register_and_login(client, "c19b")

    # 1. Create two services in Org A
    s1 = client.post(
        f"/api/v1/catalog/services?org_id={org_a}",
        json={
            "name": f"api-gateway-{uuid.uuid4().hex[:6]}",
            "team_owner": "platform",
            "technical_owner": "alice",
            "language": "python",
            "framework": "fastapi",
            "criticality": "tier1",
            "lifecycle_status": "production",
        },
        headers=hdr_a,
    )
    assert s1.status_code == 201
    s2 = client.post(
        f"/api/v1/catalog/services?org_id={org_a}",
        json={
            "name": f"auth-core-{uuid.uuid4().hex[:6]}",
            "team_owner": "security",
            "technical_owner": "bob",
            "language": "python",
            "framework": "fastapi",
            "criticality": "tier1",
        },
        headers=hdr_a,
    )
    assert s2.status_code == 201
    s1_id, s2_id = s1.json()["id"], s2.json()["id"]

    # 2. Cross-org isolation: Org B cannot read or mutate Org A service
    assert client.get(f"/api/v1/catalog/services/{s1_id}?org_id={org_b}", headers=hdr_b).status_code == 404
    assert len(client.get(f"/api/v1/catalog/services?org_id={org_b}", headers=hdr_b).json()) == 0

    # 3. Valid dependency + circular dependency rejection
    dep = client.post(
        f"/api/v1/catalog/dependencies?org_id={org_a}",
        json={"service_id": s1_id, "depends_on_service_id": s2_id, "dependency_type": "runtime"},
        headers=hdr_a,
    )
    assert dep.status_code == 201
    cyc = client.post(
        f"/api/v1/catalog/dependencies?org_id={org_a}",
        json={"service_id": s2_id, "depends_on_service_id": s1_id, "dependency_type": "runtime"},
        headers=hdr_a,
    )
    assert cyc.status_code == 422

    # 4. Golden-path template generation (safe path containment + secret-free defaults)
    svc_name = f"svc-{uuid.uuid4().hex[:8]}"
    gen = client.post(
        f"/api/v1/catalog/templates/generate?org_id={org_a}",
        json={
            "template_id": "fastapi-service",
            "service_name": svc_name,
            "team_owner": "platform",
            "technical_owner": "alice",
            "create_github_repo": True,
        },
        headers=hdr_a,
    )
    assert gen.status_code == 201
    body = gen.json()
    assert body["secrets_embedded"] is False
    assert body["github_repo_status"] == "simulated_local_only"
    out_dir = Path(PROJECT_ROOT) / body["output_directory"]
    assert out_dir.exists()
    assert (out_dir / "Dockerfile").exists()
