import uuid

from app.database.session import SessionLocal
from app.models.deployment import ContainerImage
from app.models.github import GitHubIntegration, Repository
from app.models.identity import Organization
from app.security.crypto import encrypt_secret
from app.services import kubernetes_service


def _register_and_login(client, prefix: str = "k8s8"):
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


def _create_verified_image(org_id: str) -> str:
    full_sha = uuid.uuid4().hex + uuid.uuid4().hex[:8]
    digest = f"sha256:{uuid.uuid4().hex}{uuid.uuid4().hex}"
    with SessionLocal() as db:
        org = db.get(Organization, uuid.UUID(org_id))
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=org.owner_id,
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="k8s8-bot",
            encrypted_access_token=encrypt_secret("ghp_k8s8"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name=f"acme/k8s-{uuid.uuid4().hex[:6]}",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.flush()
        img = ContainerImage(
            organization_id=uuid.UUID(org_id),
            repository_id=repo.id,
            repository_name=repo.full_name,
            image_name="acme/web",
            tag=f"sha-{full_sha}",
            commit_sha=full_sha,
            digest=digest,
            registry="ghcr.io",
            build_status="verified",
            dockerfile_path="Dockerfile",
            context_path=".",
            platform="linux/amd64",
            canonical_ref=f"ghcr.io/acme/web@{digest}",
            digest_verified=True,
        )
        db.add(img)
        db.commit()
        return str(img.id)


def test_k8s_cluster_ssrf_encryption_manifest_validation_and_helm(client):
    _, hdr_a, org_a = _register_and_login(client, "k8a")
    _, hdr_b, org_b = _register_and_login(client, "k8b")
    img_id = _create_verified_image(org_a)

    # SSRF rejected
    ssrf = client.post(
        f"/api/v1/k8s/clusters?org_id={org_a}",
        json={
            "name": "bad-k8s",
            "api_server_url": "https://127.0.0.1:6443",
            "credentials": "tok-123",
        },
        headers=hdr_a,
    )
    assert ssrf.status_code == 422

    # Valid cluster registration hides encrypted_credentials
    c1 = client.post(
        f"/api/v1/k8s/clusters?org_id={org_a}",
        json={
            "name": "eks-prod-1",
            "provider": "eks",
            "api_server_url": "https://example.com",
            "auth_mode": "oidc",
            "credentials": "secret-oidc-token-xyz",
            "allowed_namespaces": ["default", "prod"],
        },
        headers=hdr_a,
    )
    assert c1.status_code == 201
    assert "secret-oidc-token-xyz" not in c1.text
    c1_id = c1.json()["id"]

    # Validate connection
    val = client.post(f"/api/v1/k8s/clusters/{c1_id}/validate?org_id={org_a}", headers=hdr_a)
    assert val.status_code == 200
    assert val.json()["connection_status"] == "connected"

    # Manifest validation rejects privileged, hostNetwork, :latest, missing resources
    bad_manifest = """
apiVersion: apps/v1
kind: Deployment
metadata:
  name: evil
  namespace: kube-system
spec:
  template:
    spec:
      hostNetwork: true
      containers:
        - name: app
          image: docker.io/nginx:latest
          securityContext:
            privileged: true
"""
    mv_bad = client.post(
        f"/api/v1/k8s/manifests/validate?org_id={org_a}",
        json={"manifest_yaml": bad_manifest, "allowed_namespaces": ["default", "prod"]},
        headers=hdr_a,
    )
    assert mv_bad.status_code == 200
    assert mv_bad.json()["valid"] is False
    assert len(mv_bad.json()["errors"]) >= 4

    good_manifest = f"""
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: prod
spec:
  template:
    spec:
      containers:
        - name: web
          image: ghcr.io/acme/web@sha256:{'a' * 64}
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
"""
    mv_ok = client.post(
        f"/api/v1/k8s/manifests/validate?org_id={org_a}",
        json={"manifest_yaml": good_manifest, "allowed_namespaces": ["default", "prod"]},
        headers=hdr_a,
    )
    assert mv_ok.status_code == 200
    assert mv_ok.json()["valid"] is True

    # Helm install, upgrade, rollback
    helm = client.post(
        f"/api/v1/k8s/helm/releases?org_id={org_a}",
        json={
            "cluster_id": c1_id,
            "release_name": "web-api",
            "chart_name": "web-chart",
            "chart_version": "1.2.0",
            "chart_source": "oci://ghcr.io/acme/charts/web",
            "namespace": "prod",
            "image_id": img_id,
        },
        headers=hdr_a,
    )
    assert helm.status_code == 201
    h_id = helm.json()["id"]
    up = client.post(f"/api/v1/k8s/helm/releases/{h_id}/upgrade?org_id={org_a}", headers=hdr_a)
    assert up.json()["revision"] == 2
    rb = client.post(f"/api/v1/k8s/helm/releases/{h_id}/rollback?org_id={org_a}", headers=hdr_a)
    assert rb.json()["status"] == "rolled_back"

    # Multi-cluster deployment & cross-tenant rejection
    c2_id = client.post(
        f"/api/v1/k8s/clusters?org_id={org_a}",
        json={
            "name": "gke-prod-2",
            "provider": "gke",
            "api_server_url": "https://example.org",
            "credentials": "tok-2",
            "allowed_namespaces": ["prod"],
        },
        headers=hdr_a,
    ).json()["id"]

    mc = client.post(
        f"/api/v1/k8s/deployments?org_id={org_a}",
        json={
            "cluster_ids": [c1_id, c2_id],
            "image_id": img_id,
            "namespace": "prod",
            "workload_name": "web",
            "rollout_strategy": "bounded_parallel",
        },
        headers=hdr_a,
    )
    assert mc.status_code == 201
    assert len(mc.json()) == 2
    assert mc.json()[0]["image_digest"] == mc.json()[1]["image_digest"]

    # Cross-org isolation
    assert client.post(f"/api/v1/k8s/clusters/{c1_id}/validate?org_id={org_b}", headers=hdr_b).status_code == 404

    # Revoke credentials blocks subsequent deployments
    rev = client.post(f"/api/v1/k8s/clusters/{c1_id}/revoke?org_id={org_a}", headers=hdr_a)
    assert rev.json()["connection_status"] == "revoked"
    blocked = client.post(
        f"/api/v1/k8s/deployments?org_id={org_a}",
        json={"cluster_ids": [c1_id], "image_id": img_id, "namespace": "prod", "workload_name": "web"},
        headers=hdr_a,
    )
    assert blocked.status_code == 409
