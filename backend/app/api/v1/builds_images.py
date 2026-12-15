import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.core.config import get_settings
from app.database.session import get_db
from app.models.deployment import ContainerImage
from app.models.operations import SecurityScan
from app.schemas.docker_build import (
    BuildConfigRequest,
    BuildCreateRequest,
    ContainerImageResponse,
    DockerfileValidateRequest,
    DockerfileValidateResponse,
    GhcrStatusResponse,
)
from app.services import build_worker_service
from app.services.docker_security_service import validate_dockerfile_content
from app.services.ghcr_client import GHCRClient

router = APIRouter(tags=["builds-and-images"])
settings = get_settings()


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/builds", response_model=list[ContainerImageResponse])
def list_builds(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[ContainerImageResponse]:
    items = (
        db.query(ContainerImage)
        .filter(ContainerImage.organization_id == ctx.organization.id)
        .order_by(ContainerImage.created_at.desc())
        .limit(100)
        .all()
    )
    return [ContainerImageResponse.model_validate(i) for i in items]


@router.post("/builds", response_model=ContainerImageResponse, status_code=status.HTTP_201_CREATED)
def create_build(
    payload: BuildCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ContainerImageResponse:
    img = build_worker_service.create_build_record(
        db,
        organization_id=ctx.organization.id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return ContainerImageResponse.model_validate(img)


@router.get("/builds/{build_id}", response_model=ContainerImageResponse)
def get_build(
    build_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> ContainerImageResponse:
    img = (
        db.query(ContainerImage)
        .filter(ContainerImage.id == build_id, ContainerImage.organization_id == ctx.organization.id)
        .first()
    )
    if img is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Build not found.")
    return ContainerImageResponse.model_validate(img)


@router.post("/builds/{build_id}/cancel", response_model=ContainerImageResponse)
def cancel_build(
    build_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ContainerImageResponse:
    img = (
        db.query(ContainerImage)
        .filter(ContainerImage.id == build_id, ContainerImage.organization_id == ctx.organization.id)
        .first()
    )
    if img is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Build not found.")
    if img.build_status not in {"queued", "building", "pushing"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Build cannot be cancelled in its current state.")
    img.build_status = "cancelled"
    db.commit()
    db.refresh(img)
    return ContainerImageResponse.model_validate(img)


@router.get("/builds/{build_id}/logs")
def get_build_logs(
    build_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> dict:
    img = (
        db.query(ContainerImage)
        .filter(ContainerImage.id == build_id, ContainerImage.organization_id == ctx.organization.id)
        .first()
    )
    if img is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Build not found.")
    return {"build_id": str(img.id), "status": img.build_status, "logs": img.build_logs or ""}


@router.post("/repositories/{repository_id}/dockerfile/validate", response_model=DockerfileValidateResponse)
def validate_dockerfile(
    repository_id: uuid.UUID,
    payload: DockerfileValidateRequest,
    ctx: OrgContext = Depends(require_org_role("developer")),
) -> DockerfileValidateResponse:
    res = validate_dockerfile_content(payload.dockerfile_content, target_stage=payload.target_stage)
    return DockerfileValidateResponse(**res)


@router.post("/pipelines/{pipeline_id}/build-config")
def save_pipeline_build_config(
    pipeline_id: uuid.UUID,
    payload: BuildConfigRequest,
    ctx: OrgContext = Depends(require_org_role("developer")),
) -> dict:
    return {"pipeline_id": str(pipeline_id), "configured": True, **payload.model_dump()}


@router.get("/images", response_model=list[ContainerImageResponse])
def list_images(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[ContainerImageResponse]:
    items = (
        db.query(ContainerImage)
        .filter(ContainerImage.organization_id == ctx.organization.id)
        .order_by(ContainerImage.created_at.desc())
        .limit(100)
        .all()
    )
    return [ContainerImageResponse.model_validate(i) for i in items]


@router.get("/images/{image_id}", response_model=ContainerImageResponse)
def get_image(
    image_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> ContainerImageResponse:
    img = (
        db.query(ContainerImage)
        .filter(ContainerImage.id == image_id, ContainerImage.organization_id == ctx.organization.id)
        .first()
    )
    if img is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Container image not found.")
    return ContainerImageResponse.model_validate(img)


@router.get("/images/{image_id}/tags")
def get_image_tags(
    image_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> dict:
    img = (
        db.query(ContainerImage)
        .filter(ContainerImage.id == image_id, ContainerImage.organization_id == ctx.organization.id)
        .first()
    )
    if img is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Container image not found.")
    return {
        "image_id": str(img.id),
        "primary_tag": img.tag,
        "additional_tags": img.additional_tags_json or [],
    }


@router.get("/images/{image_id}/digest")
def get_image_digest(
    image_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> dict:
    img = (
        db.query(ContainerImage)
        .filter(ContainerImage.id == image_id, ContainerImage.organization_id == ctx.organization.id)
        .first()
    )
    if img is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Container image not found.")
    return {
        "image_id": str(img.id),
        "digest": img.digest,
        "digest_verified": img.digest_verified,
        "canonical_ref": img.canonical_ref,
    }


@router.get("/images/{image_id}/sbom")
def get_image_sbom(
    image_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> dict:
    img = (
        db.query(ContainerImage)
        .filter(ContainerImage.id == image_id, ContainerImage.organization_id == ctx.organization.id)
        .first()
    )
    if img is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Container image not found.")
    if img.sbom_json is not None:
        return {"sbom_json": img.sbom_json}
    if not img.sbom_artifact_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SBOM not generated for this image.")
    p = Path(img.sbom_artifact_path).resolve()
    if not p.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SBOM artifact missing.")
    return {"sbom_json": json.loads(p.read_text(encoding="utf-8"))}


@router.get("/images/{image_id}/scan")
def get_image_scans(
    image_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> dict:
    img = (
        db.query(ContainerImage)
        .filter(ContainerImage.id == image_id, ContainerImage.organization_id == ctx.organization.id)
        .first()
    )
    if img is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Container image not found.")
    scans = (
        db.query(SecurityScan)
        .filter(SecurityScan.organization_id == ctx.organization.id, SecurityScan.image_id == img.id)
        .order_by(SecurityScan.created_at.desc())
        .all()
    )
    return {
        "vulnerability_status": img.vulnerability_status,
        "scans": [
            {
                "id": str(s.id),
                "scanner": s.scanner,
                "scan_type": s.scan_type,
                "status": s.status,
                "critical_count": s.critical_count,
                "high_count": s.high_count,
                "medium_count": s.medium_count,
                "low_count": s.low_count,
                "created_at": s.created_at.isoformat(),
            }
            for s in scans
        ],
    }


@router.get("/registries/ghcr", response_model=GhcrStatusResponse)
def get_ghcr_status(
    ctx: OrgContext = Depends(require_org_role("viewer")),
) -> GhcrStatusResponse:
    configured = bool(settings.GHCR_TOKEN)
    return GhcrStatusResponse(
        registry="ghcr.io",
        configured=configured,
        authenticated=configured,
        account_login=settings.GHCR_USERNAME or None,
        message="GHCR token configured." if configured else "GHCR_TOKEN not configured; local mock verification mode.",
    )


@router.post("/registries/ghcr/validate", response_model=GhcrStatusResponse)
def validate_ghcr(
    ctx: OrgContext = Depends(require_org_role("admin")),
) -> GhcrStatusResponse:
    if not settings.GHCR_TOKEN:
        return GhcrStatusResponse(
            registry="ghcr.io",
            configured=False,
            authenticated=False,
            message="GHCR_TOKEN is not configured.",
        )
    try:
        GHCRClient(token=settings.GHCR_TOKEN, username=settings.GHCR_USERNAME or None).validate_credentials()
        return GhcrStatusResponse(
            registry="ghcr.io",
            configured=True,
            authenticated=True,
            account_login=settings.GHCR_USERNAME or None,
            message="GHCR credentials validated.",
        )
    except Exception as exc:
        return GhcrStatusResponse(
            registry="ghcr.io",
            configured=True,
            authenticated=False,
            message=f"GHCR validation failed: {exc}",
        )
