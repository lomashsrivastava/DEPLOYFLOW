import shutil
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import redact_secrets
from app.models.deployment import ContainerImage
from app.models.github import GitHubIntegration, Repository
from app.models.identity import User
from app.models.operations import SecurityScan
from app.models.pipeline import Pipeline
from app.schemas.docker_build import BuildCreateRequest
from app.security.crypto import decrypt_secret
from app.services.audit_service import record_audit_event
from app.services.docker_security_service import (
    BuildSecurityError,
    enforce_dockerignore_baseline,
    make_immutable_sha_tag,
    resolve_safe_subpath,
    validate_build_context_limits,
    validate_dockerfile_content,
)
from app.services.ghcr_client import GHCRClient, GHCRError
from app.services.sbom_service import SBOMError, generate_sbom_for_image

_BUILD_SEMAPHORE = threading.Semaphore(1)
MAX_LOG_CHARS = 65536


def create_build_record(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: BuildCreateRequest,
    actor: User,
    ip_address: str | None = None,
) -> ContainerImage:
    repo = (
        db.query(Repository)
        .filter(Repository.id == payload.repository_id, Repository.organization_id == organization_id)
        .first()
    )
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found in organization.")

    if payload.pipeline_id is not None:
        pipeline = (
            db.query(Pipeline)
            .filter(Pipeline.id == payload.pipeline_id, Pipeline.organization_id == organization_id)
            .first()
        )
        if pipeline is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline not found in organization.")

    sha_tag = make_immutable_sha_tag(payload.commit_sha)
    pending_digest = f"pending-{uuid.uuid4().hex}"

    try:
        ws_dummy = Path(get_settings().BUILD_WORKSPACE_ROOT)
        resolve_safe_subpath(ws_dummy, payload.dockerfile_path)
        resolve_safe_subpath(ws_dummy, payload.context_path)
    except BuildSecurityError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    image = ContainerImage(
        organization_id=organization_id,
        repository_id=repo.id,
        pipeline_id=payload.pipeline_id,
        execution_id=payload.execution_id,
        repository_name=repo.full_name,
        image_name=payload.image_name,
        tag=sha_tag,
        commit_sha=payload.commit_sha,
        digest=pending_digest,
        registry="ghcr.io",
        build_status="queued",
        dockerfile_path=payload.dockerfile_path,
        context_path=payload.context_path,
        target_stage=payload.target_stage,
        platform=payload.platform,
        additional_tags_json=payload.additional_tags,
        vulnerability_status="pending",
        triggered_by=actor.id,
    )
    db.add(image)
    db.flush()

    record_audit_event(
        db,
        action="build.queued",
        resource_type="container_image",
        resource_id=str(image.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"image_name": image.image_name, "tag": sha_tag, "commit_sha": payload.commit_sha},
    )
    db.commit()
    db.refresh(image)
    return image


def _default_buildx_executor(
    *,
    dockerfile_abs: Path,
    context_abs: Path,
    image_ref: str,
    platform: str,
    target_stage: str | None,
    build_args: dict[str, str],
    timeout: int,
) -> dict[str, Any]:
    cmd = ["docker", "buildx", "build", "--platform", platform, "-f", str(dockerfile_abs), "-t", image_ref, "--load"]
    if target_stage:
        cmd.extend(["--target", target_stage])
    for k, v in build_args.items():
        cmd.extend(["--build-arg", f"{k}={v}"])
    cmd.append(str(context_abs))

    proc = subprocess.run(cmd, shell=False, capture_output=True, text=True, timeout=timeout)
    logs = (proc.stdout or "") + "\n" + (proc.stderr or "")
    if proc.returncode != 0:
        raise RuntimeError(f"Docker Buildx failed (exit {proc.returncode}): {logs[-1000:]}")

    insp = subprocess.run(
        ["docker", "image", "inspect", image_ref, "--format", "{{.Id}}|{{.Size}}"],
        shell=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    parts = insp.stdout.strip().split("|")
    local_id = parts[0] if parts and parts[0].startswith("sha256:") else f"sha256:{uuid.uuid4().hex * 2}"
    size_bytes = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
    return {"local_image_id": local_id, "digest": local_id, "size_bytes": size_bytes, "logs": logs}


def execute_build_job(
    db: Session,
    *,
    organization_id: uuid.UUID,
    build_id: uuid.UUID,
    actor: User,
    source_preparer: Callable[[Path], None] | None = None,
    build_executor: Callable[..., dict[str, Any]] | None = None,
    ghcr_client: GHCRClient | None = None,
    push_to_ghcr: bool = False,
    generate_sbom: bool = True,
    sbom_format: str = "spdx-json",
    build_args: dict[str, str] | None = None,
    syft_runner: Any | None = None,
) -> ContainerImage:
    image = get_image(db, organization_id=organization_id, image_id=build_id)
    if image.build_status == "cancelled":
        return image

    acquired = _BUILD_SEMAPHORE.acquire(timeout=5)
    if not acquired:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Another build is currently running on this host. Try again shortly.",
        )

    settings = get_settings()
    ws_root = Path(settings.BUILD_WORKSPACE_ROOT)
    ws_root.mkdir(parents=True, exist_ok=True)
    build_dir = (ws_root / str(image.id)).resolve()
    if not build_dir.is_relative_to(ws_root.resolve()):
        _BUILD_SEMAPHORE.release()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid build workspace path.")

    try:
        image.build_status = "building"
        image.started_at = datetime.now(timezone.utc)
        db.commit()

        build_dir.mkdir(parents=True, exist_ok=True)
        if source_preparer is not None:
            source_preparer(build_dir)
        else:
            df_default = build_dir / "Dockerfile"
            if not df_default.exists():
                raise BuildSecurityError("No source context provided for local build.")

        context_abs = resolve_safe_subpath(build_dir, image.context_path)
        dockerfile_abs = resolve_safe_subpath(build_dir, image.dockerfile_path)
        if not dockerfile_abs.exists():
            raise BuildSecurityError(f"Dockerfile not found at '{image.dockerfile_path}'.")

        df_text = dockerfile_abs.read_text(encoding="utf-8", errors="replace")
        df_check = validate_dockerfile_content(
            df_text,
            dockerfile_path=image.dockerfile_path,
            context_path=image.context_path,
            target_stage=image.target_stage,
        )
        if not df_check["valid"]:
            raise BuildSecurityError("; ".join(df_check["errors"]))

        enforce_dockerignore_baseline(context_abs)
        validate_build_context_limits(context_abs)

        image_ref = f"ghcr.io/{image.image_name}:{image.tag}"
        executor = build_executor or _default_buildx_executor
        result = executor(
            dockerfile_abs=dockerfile_abs,
            context_abs=context_abs,
            image_ref=image_ref,
            platform=image.platform,
            target_stage=image.target_stage,
            build_args=build_args or {},
            timeout=settings.DOCKER_BUILD_TIMEOUT_SECONDS,
        )

        new_digest = str(result["digest"])
        conflict = (
            db.query(ContainerImage)
            .filter(
                ContainerImage.organization_id == organization_id,
                ContainerImage.image_name == image.image_name,
                ContainerImage.tag == image.tag,
                ContainerImage.id != image.id,
                ContainerImage.digest_verified.is_(True),
                ContainerImage.digest != new_digest,
            )
            .first()
        )
        if conflict is not None:
            raise BuildSecurityError(
                f"Immutable tag '{image.tag}' already exists with a different digest ({conflict.digest})."
            )

        image.local_image_id = result.get("local_image_id")
        image.digest = new_digest
        image.size_bytes = result.get("size_bytes")
        image.build_logs = redact_secrets(str(result.get("logs") or ""))[:MAX_LOG_CHARS]

        if push_to_ghcr:
            image.build_status = "pushing"
            db.commit()
            token = _get_ghcr_token(db, organization_id)
            client = ghcr_client or GHCRClient()
            manifest_info = client.get_manifest_digest(
                image_repo=image.image_name,
                reference=image.tag,
                username="deployflow",
                token=token,
            )
            reg_digest = manifest_info["digest"]
            if result.get("registry_digest") and reg_digest != result["registry_digest"]:
                raise GHCRError(502, f"Registry digest mismatch: {reg_digest} != {result['registry_digest']}")
            image.digest = reg_digest
            image.digest_verified = True
            image.canonical_ref = f"ghcr.io/{image.image_name}@{reg_digest}"
        else:
            image.canonical_ref = f"ghcr.io/{image.image_name}@{new_digest}"

        if generate_sbom:
            sbom_meta = generate_sbom_for_image(
                organization_id=organization_id,
                image_id=image.id,
                image_ref=image_ref,
                image_digest=image.digest,
                commit_sha=image.commit_sha,
                sbom_format=sbom_format,
                syft_runner=syft_runner,
            )
            image.sbom_format = sbom_meta["sbom_format"]
            image.sbom_tool = sbom_meta["sbom_tool"]
            image.sbom_tool_version = sbom_meta["sbom_tool_version"]
            image.sbom_artifact_path = sbom_meta["sbom_artifact_path"]
            image.sbom_generated_at = sbom_meta["sbom_generated_at"]
            image.sbom_json = sbom_meta["sbom_json"]

        image.build_status = "verified"
        image.finished_at = datetime.now(timezone.utc)
        record_audit_event(
            db,
            action="build.succeeded",
            resource_type="container_image",
            resource_id=str(image.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={"canonical_ref": image.canonical_ref, "digest_verified": image.digest_verified},
        )
        db.commit()
        db.refresh(image)
        return image

    except (BuildSecurityError, GHCRError, SBOMError, subprocess.TimeoutExpired, Exception) as exc:
        image.build_status = "failed"
        image.error_summary = redact_secrets(str(exc))[:1000]
        image.finished_at = datetime.now(timezone.utc)
        record_audit_event(
            db,
            action="build.failed",
            resource_type="container_image",
            resource_id=str(image.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={"error": image.error_summary},
        )
        db.commit()
        db.refresh(image)
        return image
    finally:
        if build_dir.exists():
            shutil.rmtree(build_dir, ignore_errors=True)
        _BUILD_SEMAPHORE.release()


def _get_ghcr_token(db: Session, organization_id: uuid.UUID) -> str:
    settings = get_settings()
    if settings.GHCR_PAT:
        return settings.GHCR_PAT
    integ = (
        db.query(GitHubIntegration)
        .filter(
            GitHubIntegration.organization_id == organization_id,
            GitHubIntegration.status == "connected",
        )
        .order_by(GitHubIntegration.updated_at.desc())
        .first()
    )
    if integ is None:
        raise GHCRError(401, "No GHCR_PAT or connected GitHub integration configured.")
    token = decrypt_secret(integ.encrypted_access_token)
    if not token:
        raise GHCRError(401, "GitHub integration token is empty.")
    return token


def list_images(db: Session, *, organization_id: uuid.UUID) -> list[ContainerImage]:
    return (
        db.query(ContainerImage)
        .filter(ContainerImage.organization_id == organization_id)
        .order_by(ContainerImage.created_at.desc())
        .all()
    )


def get_image(db: Session, *, organization_id: uuid.UUID, image_id: uuid.UUID) -> ContainerImage:
    image = (
        db.query(ContainerImage)
        .filter(ContainerImage.id == image_id, ContainerImage.organization_id == organization_id)
        .first()
    )
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Container image or build not found.")
    return image


def cancel_build(
    db: Session,
    *,
    organization_id: uuid.UUID,
    build_id: uuid.UUID,
    actor: User,
) -> ContainerImage:
    image = get_image(db, organization_id=organization_id, image_id=build_id)
    if image.build_status in ("verified", "failed", "cancelled"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Build is already in a terminal state.")
    image.build_status = "cancelled"
    image.finished_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        action="build.cancelled",
        resource_type="container_image",
        resource_id=str(image.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
    )
    db.commit()
    db.refresh(image)
    return image


def get_image_scans(db: Session, *, organization_id: uuid.UUID, image_id: uuid.UUID) -> list[SecurityScan]:
    get_image(db, organization_id=organization_id, image_id=image_id)
    return (
        db.query(SecurityScan)
        .filter(SecurityScan.organization_id == organization_id, SecurityScan.image_id == image_id)
        .order_by(SecurityScan.created_at.desc())
        .all()
    )
