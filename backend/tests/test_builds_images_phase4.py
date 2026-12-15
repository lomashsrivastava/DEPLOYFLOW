import uuid
from pathlib import Path

import pytest

from app.database.session import SessionLocal
from app.models.github import GitHubIntegration, Repository
from app.models.identity import User
from app.security.crypto import encrypt_secret
from app.services import build_worker_service
from app.services.docker_security_service import (
    BuildSecurityError,
    enforce_dockerignore_baseline,
    make_immutable_sha_tag,
    resolve_safe_subpath,
    validate_dockerfile_content,
)
from app.services.ghcr_client import GHCRError
from app.services.sbom_service import SBOMError, validate_sbom_document


def _unique_email(prefix: str = "img") -> str:
    return f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"


def _setup_org_repo(client, prefix: str = "img"):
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
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]

    with SessionLocal() as db:
        integ = GitHubIntegration(
            organization_id=uuid.UUID(org_id),
            user_id=uuid.UUID(reg["id"]),
            github_user_id=int(uuid.uuid4().int % 1_000_000),
            github_account_login="build-bot",
            encrypted_access_token=encrypt_secret("ghp_build_secret_123"),
            status="connected",
        )
        db.add(integ)
        db.flush()
        repo = Repository(
            organization_id=uuid.UUID(org_id),
            integration_id=integ.id,
            github_repo_id=int(uuid.uuid4().int % 1_000_000_000),
            full_name="acme/container-app",
            default_branch="main",
            is_private=True,
        )
        db.add(repo)
        db.commit()
        repo_id = str(repo.id)
    return reg, hdr, org_id, repo_id


class FakeGHCRClient:
    def __init__(self, digest: str = "sha256:" + ("a" * 64), fail_auth: bool = False):
        self.digest = digest
        self.fail_auth = fail_auth

    def validate_credentials(self, **kwargs):
        if self.fail_auth:
            raise GHCRError(401, "GHCR rejected credentials.")
        return True

    def get_manifest_digest(self, **kwargs):
        if self.fail_auth:
            raise GHCRError(401, "Unauthorized")
        return {"digest": self.digest, "media_type": "application/vnd.oci.image.manifest.v1+json", "manifest": {}}


def test_dockerfile_validation_and_context_security(tmp_path: Path):
    with pytest.raises(BuildSecurityError):
        resolve_safe_subpath(tmp_path, "../../etc/passwd")
    with pytest.raises(BuildSecurityError):
        resolve_safe_subpath(tmp_path, "/etc/passwd")

    enforce_dockerignore_baseline(tmp_path)
    di = (tmp_path / ".dockerignore").read_text(encoding="utf-8")
    assert ".env" in di
    assert "*.pem" in di

    bad_df = "FROM ubuntu:latest\nRUN docker --privileged -v /var/run/docker.sock:/var/run/docker.sock"
    res = validate_dockerfile_content(bad_df)
    assert res["valid"] is False
    assert len(res["errors"]) >= 2

    good_df = "FROM python:3.12-slim AS builder\nRUN echo ok\nFROM python:3.12-slim AS runtime\nCOPY --from=builder /app /app"
    res_ok = validate_dockerfile_content(good_df, target_stage="runtime")
    assert res_ok["valid"] is True
    assert res_ok["stages"] == ["builder", "runtime"]


def test_full_sha_validation_and_invalid_build_args(client):
    _, hdr, org_id, repo_id = _setup_org_repo(client, "sha")
    full_sha = "0123456789abcdef0123456789abcdef01234567"
    assert make_immutable_sha_tag(full_sha) == f"sha-{full_sha}"

    with pytest.raises(BuildSecurityError):
        make_immutable_sha_tag("0123456")

    bad_sha = client.post(
        f"/api/v1/builds?org_id={org_id}",
        json={"repository_id": repo_id, "commit_sha": "abc123", "image_name": "acme/app"},
        headers=hdr,
    )
    assert bad_sha.status_code == 422

    bad_arg = client.post(
        f"/api/v1/builds?org_id={org_id}",
        json={
            "repository_id": repo_id,
            "commit_sha": full_sha,
            "image_name": "acme/app",
            "build_args": {"API_SECRET_KEY": "123"},
        },
        headers=hdr,
    )
    assert bad_arg.status_code == 422


def test_build_execution_ghcr_digest_sbom_and_conflict_protection(client):
    user, hdr, org_id, repo_id = _setup_org_repo(client, "bld")
    _, outsider_hdr, _, _ = _setup_org_repo(client, "bldout")
    full_sha = "abcdef0123456789abcdef0123456789abcdef01"

    create_res = client.post(
        f"/api/v1/builds?org_id={org_id}",
        json={
            "repository_id": repo_id,
            "commit_sha": full_sha,
            "image_name": "acme/api-service",
            "platform": "linux/amd64",
            "sbom_format": "cyclonedx-json",
        },
        headers=hdr,
    )
    assert create_res.status_code == 201
    build_id = uuid.UUID(create_res.json()["id"])
    assert create_res.json()["tag"] == f"sha-{full_sha}"

    def fake_prep(ws: Path):
        (ws / "Dockerfile").write_text("FROM python:3.12-slim\nWORKDIR /app\n", encoding="utf-8")

    expected_digest = "sha256:" + ("b" * 64)

    def fake_exec(**kwargs):
        return {
            "local_image_id": expected_digest,
            "digest": expected_digest,
            "registry_digest": expected_digest,
            "size_bytes": 42000000,
            "logs": "Step 1/2 : FROM python:3.12-slim\nAuthorization: Bearer ghp_leak_1234567890",
        }

    with SessionLocal() as db:
        actor = db.get(User, uuid.UUID(user["id"]))
        built = build_worker_service.execute_build_job(
            db,
            organization_id=uuid.UUID(org_id),
            build_id=build_id,
            actor=actor,
            source_preparer=fake_prep,
            build_executor=fake_exec,
            ghcr_client=FakeGHCRClient(digest=expected_digest),
            push_to_ghcr=True,
            generate_sbom=True,
            sbom_format="cyclonedx-json",
        )
        assert built.build_status == "verified"
        assert built.digest_verified is True
        assert built.canonical_ref == f"ghcr.io/acme/api-service@{expected_digest}"
        assert built.sbom_format == "cyclonedx-json"
        assert "ghp_leak_1234567890" not in (built.build_logs or "")

    assert client.get(f"/api/v1/images/{build_id}/digest?org_id={org_id}", headers=hdr).json()["digest_verified"] is True
    assert client.get(f"/api/v1/images/{build_id}/sbom?org_id={org_id}", headers=hdr).json()["sbom_json"]["bomFormat"] == "CycloneDX"
    assert client.get(f"/api/v1/images/{build_id}?org_id={org_id}", headers=outsider_hdr).status_code == 403

    create_res2 = client.post(
        f"/api/v1/builds?org_id={org_id}",
        json={"repository_id": repo_id, "commit_sha": full_sha, "image_name": "acme/api-service"},
        headers=hdr,
    )
    build_id2 = uuid.UUID(create_res2.json()["id"])

    def fake_exec_diff(**kwargs):
        return {"local_image_id": "sha256:" + ("c" * 64), "digest": "sha256:" + ("c" * 64), "logs": "ok"}

    with SessionLocal() as db:
        actor = db.get(User, uuid.UUID(user["id"]))
        conflict_build = build_worker_service.execute_build_job(
            db,
            organization_id=uuid.UUID(org_id),
            build_id=build_id2,
            actor=actor,
            source_preparer=fake_prep,
            build_executor=fake_exec_diff,
            push_to_ghcr=False,
            generate_sbom=False,
        )
        assert conflict_build.build_status == "failed"
        assert "Immutable tag" in (conflict_build.error_summary or "")


def test_sbom_validation_rejects_invalid_format():
    with pytest.raises(SBOMError):
        validate_sbom_document({"invalid": True}, "spdx-json")
    with pytest.raises(SBOMError):
        validate_sbom_document({"bomFormat": "Other"}, "cyclonedx-json")
