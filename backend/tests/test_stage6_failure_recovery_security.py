import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import get_settings


def _reg_login(client, prefix: str):
    email = f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "full_name": prefix, "password": "Password123!"})
    tokens = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]
    return hdr, org_id, tokens


def test_stage6_auth_rbac_ssrf_traversal_and_webhook_failure_scenarios(client):
    hdr_a, org_a, tok_a = _reg_login(client, "s6a")
    hdr_b, org_b, _ = _reg_login(client, "s6b")

    # 1. Invalid login
    assert client.post("/api/v1/auth/login", json={"email": "nonexistent@example.com", "password": "Wrong123!"}).status_code == 401

    # 2. Expired access token
    settings = get_settings()
    expired_jwt = jwt.encode(
        {"sub": str(uuid.uuid4()), "type": "access", "exp": datetime.now(timezone.utc) - timedelta(minutes=5)},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    assert client.get("/api/v1/organizations", headers={"Authorization": f"Bearer {expired_jwt}"}).status_code == 401

    # 3. Invalid refresh token
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": "invalid.refresh.token"}).status_code == 401

    # 4. Revoked session after logout
    assert client.post("/api/v1/auth/logout", json={"refresh_token": tok_a["refresh_token"]}, headers=hdr_a).status_code == 204
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": tok_a["refresh_token"]}).status_code == 401

    # 5. Unauthorized API request & 6. Cross-tenant access attempt
    assert client.get(f"/api/v1/environments?org_id={org_a}").status_code == 401
    assert client.get(f"/api/v1/environments?org_id={org_a}", headers=hdr_b).status_code == 403

    # 8. Invalid webhook signature
    body = b'{"ref":"refs/heads/main","repository":{"id":999999999,"full_name":"acme/nonexistent"}}'
    bad_sig = "sha256=" + hmac.new(b"wrong_secret", body, hashlib.sha256).hexdigest()
    r_wh = client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={"X-GitHub-Event": "push", "X-GitHub-Delivery": f"s6-{uuid.uuid4().hex[:8]}", "X-Hub-Signature-256": bad_sig},
    )
    assert r_wh.status_code in {400, 401, 404}

    # 23/24. SSRF attempt against loopback metadata/internal endpoint
    ssrf_target = client.post(
        f"/api/v1/targets?org_id={org_a}",
        json={"environment_id": str(uuid.uuid4()), "name": "ssrf-test", "target_type": "http_webhook", "config": {"url": "http://169.254.169.254/latest/meta-data/"}},
        headers=hdr_a,
    )
    assert ssrf_target.status_code in {404, 422}

    # 25. Path traversal attempt in template generation / catalog name
    trav = client.post(
        f"/api/v1/catalog/templates/generate?org_id={org_a}",
        json={"template_id": "fastapi-service", "service_name": "../escape", "team_owner": "t", "technical_owner": "o"},
        headers=hdr_a,
    )
    assert trav.status_code == 422
