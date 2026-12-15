import uuid


def _register_and_login(client, prefix: str = "tf7"):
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


def test_terraform_workspace_policy_approval_state_and_drift(client):
    _, hdr_a, org_a = _register_and_login(client, "t7a")
    _, hdr_b, org_b = _register_and_login(client, "t7b")

    mods = client.get(f"/api/v1/terraform/modules?org_id={org_a}", headers=hdr_a)
    assert mods.status_code == 200
    assert len(mods.json()) >= 1

    ws = client.post(
        f"/api/v1/terraform/workspaces?org_id={org_a}",
        json={"name": "prod-vpc", "backend_type": "local", "terraform_version": "1.9.8"},
        headers=hdr_a,
    )
    assert ws.status_code == 201
    ws_id = ws.json()["id"]

    # Policy violation (local-exec)
    bad_plan = client.post(
        f"/api/v1/terraform/workspaces/{ws_id}/plan?org_id={org_a}",
        json={
            "action": "plan",
            "hcl_content": 'resource "null_resource" "x" { provisioner "local-exec" { command = "id" } }',
        },
        headers=hdr_a,
    )
    assert bad_plan.status_code == 201
    assert bad_plan.json()["policy_passed"] is False
    assert client.post(
        f"/api/v1/terraform/plans/{bad_plan.json()['id']}/approve?org_id={org_a}",
        json={},
        headers=hdr_a,
    ).status_code == 409

    # Valid plan -> approve -> apply -> encrypted state recorded
    good_plan = client.post(
        f"/api/v1/terraform/workspaces/{ws_id}/plan?org_id={org_a}",
        json={"action": "plan", "hcl_content": 'resource "aws_vpc" "main" { cidr_block = "10.0.0.0/16" }'},
        headers=hdr_a,
    )
    assert good_plan.status_code == 201
    p_id = good_plan.json()["id"]

    # Cannot apply before approval
    assert client.post(f"/api/v1/terraform/plans/{p_id}/apply?org_id={org_a}", headers=hdr_a).status_code == 409

    app_res = client.post(
        f"/api/v1/terraform/plans/{p_id}/approve?org_id={org_a}",
        json={"comment": "Approved VPC"},
        headers=hdr_a,
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"

    applied = client.post(f"/api/v1/terraform/plans/{p_id}/apply?org_id={org_a}", headers=hdr_a)
    assert applied.status_code == 200
    assert applied.json()["status"] == "succeeded"

    state = client.get(f"/api/v1/terraform/workspaces/{ws_id}/state?org_id={org_a}", headers=hdr_a)
    assert state.status_code == 200
    assert len(state.json()) == 1
    assert "encrypted_state_blob" not in state.json()[0]

    drift = client.post(
        f"/api/v1/terraform/workspaces/{ws_id}/drift-check?org_id={org_a}",
        json={"simulate_drifted": True, "resources_drifted": 2},
        headers=hdr_a,
    )
    assert drift.status_code == 201
    assert drift.json()["drifted"] is True
    assert drift.json()["resources_drifted"] == 2

    # Cross-org isolation
    assert client.get(f"/api/v1/terraform/workspaces/{ws_id}/state?org_id={org_b}", headers=hdr_b).status_code == 404
