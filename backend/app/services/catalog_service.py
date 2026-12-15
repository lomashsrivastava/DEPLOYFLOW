import uuid
from pathlib import Path
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.models.catalog import ServiceCatalogEntry, ServiceDependency
from app.models.github import Repository
from app.models.identity import User
from app.schemas.catalog_phase19 import (
    GoldenPathGenerateRequest,
    ServiceCatalogCreateRequest,
    ServiceCatalogUpdateRequest,
    ServiceDependencyCreateRequest,
)
from app.security.ssrf import SSRFValidationError, validate_outbound_url
from app.services.audit_service import record_audit_event

_GOLDEN_TEMPLATES: dict[str, dict[str, str]] = {
    "fastapi-service": {
        "template_id": "fastapi-service",
        "name": "FastAPI Microservice",
        "version": "1.2.0",
        "language": "python",
        "framework": "fastapi",
        "description": "Production-ready FastAPI service with health endpoint, non-root Dockerfile, and CI workflow.",
    },
    "react-vite-app": {
        "template_id": "react-vite-app",
        "name": "React + Vite SPA",
        "version": "1.1.0",
        "language": "typescript",
        "framework": "react-vite",
        "description": "TypeScript React SPA with Vitest and static Nginx/Vite build config.",
    },
    "python-worker": {
        "template_id": "python-worker",
        "name": "Celery Background Worker",
        "version": "1.0.0",
        "language": "python",
        "framework": "celery",
        "description": "Bounded-concurrency background worker with healthcheck and non-root container.",
    },
}


def _validate_repository_ownership(db: Session, *, organization_id: uuid.UUID, repository_id: uuid.UUID | None) -> None:
    if repository_id is None:
        return
    repo = (
        db.query(Repository)
        .filter(Repository.id == repository_id, Repository.organization_id == organization_id)
        .first()
    )
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found in this organization.",
        )


def create_service(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: ServiceCatalogCreateRequest,
    actor: User,
    ip_address: str | None,
) -> ServiceCatalogEntry:
    _validate_repository_ownership(db, organization_id=organization_id, repository_id=payload.repository_id)
    if payload.runbook_url:
        try:
            validate_outbound_url(payload.runbook_url)
        except SSRFValidationError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid runbook URL: {exc}") from exc

    entry = ServiceCatalogEntry(
        organization_id=organization_id,
        repository_id=payload.repository_id,
        name=payload.name.strip(),
        description=payload.description,
        team_owner=payload.team_owner.strip(),
        technical_owner=payload.technical_owner.strip(),
        lifecycle_status=payload.lifecycle_status,
        language=payload.language.strip(),
        framework=payload.framework.strip(),
        criticality=payload.criticality,
        runbook_url=payload.runbook_url,
        docs_available=payload.docs_available,
        metadata_json=payload.metadata_json,
    )
    db.add(entry)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Service name already exists in organization.")

    record_audit_event(
        db,
        action="catalog.service.created",
        resource_type="service_catalog_entry",
        resource_id=str(entry.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": entry.name, "criticality": entry.criticality},
    )
    db.commit()
    db.refresh(entry)
    return entry


def list_services(
    db: Session,
    *,
    organization_id: uuid.UUID,
    search: str | None = None,
    lifecycle_status: str | None = None,
    criticality: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[ServiceCatalogEntry]:
    q = db.query(ServiceCatalogEntry).filter(ServiceCatalogEntry.organization_id == organization_id)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(ServiceCatalogEntry.name.ilike(term) | ServiceCatalogEntry.team_owner.ilike(term))
    if lifecycle_status:
        q = q.filter(ServiceCatalogEntry.lifecycle_status == lifecycle_status)
    if criticality:
        q = q.filter(ServiceCatalogEntry.criticality == criticality)
    return q.order_by(ServiceCatalogEntry.created_at.desc()).offset(offset).limit(min(limit, 100)).all()


def get_service(db: Session, *, organization_id: uuid.UUID, service_id: uuid.UUID) -> ServiceCatalogEntry:
    entry = (
        db.query(ServiceCatalogEntry)
        .filter(ServiceCatalogEntry.id == service_id, ServiceCatalogEntry.organization_id == organization_id)
        .first()
    )
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service catalog entry not found.")
    return entry


def update_service(
    db: Session,
    *,
    organization_id: uuid.UUID,
    service_id: uuid.UUID,
    payload: ServiceCatalogUpdateRequest,
    actor: User,
    ip_address: str | None,
) -> ServiceCatalogEntry:
    entry = get_service(db, organization_id=organization_id, service_id=service_id)
    if payload.repository_id is not None:
        _validate_repository_ownership(db, organization_id=organization_id, repository_id=payload.repository_id)
        entry.repository_id = payload.repository_id
    if payload.runbook_url:
        try:
            validate_outbound_url(payload.runbook_url)
        except SSRFValidationError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid runbook URL: {exc}") from exc
        entry.runbook_url = payload.runbook_url
    for field in ("description", "team_owner", "technical_owner", "lifecycle_status", "criticality", "docs_available", "metadata_json"):
        val = getattr(payload, field)
        if val is not None:
            setattr(entry, field, val)

    record_audit_event(
        db,
        action="catalog.service.updated",
        resource_type="service_catalog_entry",
        resource_id=str(entry.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"lifecycle_status": entry.lifecycle_status},
    )
    db.commit()
    db.refresh(entry)
    return entry


def delete_service(
    db: Session,
    *,
    organization_id: uuid.UUID,
    service_id: uuid.UUID,
    actor: User,
    ip_address: str | None,
) -> None:
    entry = get_service(db, organization_id=organization_id, service_id=service_id)
    record_audit_event(
        db,
        action="catalog.service.deleted",
        resource_type="service_catalog_entry",
        resource_id=str(entry.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": entry.name},
    )
    db.delete(entry)
    db.commit()


def _creates_cycle(db: Session, *, organization_id: uuid.UUID, src_id: uuid.UUID, tgt_id: uuid.UUID) -> bool:
    if src_id == tgt_id:
        return True
    rows = db.query(ServiceDependency).filter(ServiceDependency.organization_id == organization_id).all()
    adj: dict[uuid.UUID, list[uuid.UUID]] = {}
    for row in rows:
        adj.setdefault(row.service_id, []).append(row.depends_on_service_id)
    adj.setdefault(src_id, []).append(tgt_id)

    # Check if tgt_id can reach src_id
    visited: set[uuid.UUID] = set()
    stack = [tgt_id]
    while stack:
        curr = stack.pop()
        if curr == src_id:
            return True
        if curr in visited:
            continue
        visited.add(curr)
        stack.extend(adj.get(curr, []))
    return False


def add_dependency(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: ServiceDependencyCreateRequest,
    actor: User,
    ip_address: str | None,
) -> ServiceDependency:
    get_service(db, organization_id=organization_id, service_id=payload.service_id)
    get_service(db, organization_id=organization_id, service_id=payload.depends_on_service_id)
    if _creates_cycle(
        db,
        organization_id=organization_id,
        src_id=payload.service_id,
        tgt_id=payload.depends_on_service_id,
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Circular service dependency detected.",
        )

    dep = ServiceDependency(
        organization_id=organization_id,
        service_id=payload.service_id,
        depends_on_service_id=payload.depends_on_service_id,
        dependency_type=payload.dependency_type,
    )
    db.add(dep)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Dependency already exists.")

    record_audit_event(
        db,
        action="catalog.dependency.added",
        resource_type="service_dependency",
        resource_id=str(dep.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"service_id": str(payload.service_id), "depends_on": str(payload.depends_on_service_id)},
    )
    db.commit()
    db.refresh(dep)
    return dep


def list_dependencies(db: Session, *, organization_id: uuid.UUID) -> list[ServiceDependency]:
    return (
        db.query(ServiceDependency)
        .filter(ServiceDependency.organization_id == organization_id)
        .order_by(ServiceDependency.created_at.desc())
        .all()
    )


def list_templates() -> list[dict[str, str]]:
    return list(_GOLDEN_TEMPLATES.values())


def generate_from_template(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: GoldenPathGenerateRequest,
    actor: User,
    ip_address: str | None,
) -> dict[str, Any]:
    tmpl = _GOLDEN_TEMPLATES.get(payload.template_id)
    if tmpl is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Golden-path template not found.")

    base_root = (Path(PROJECT_ROOT) / "data" / "generated_templates" / str(organization_id)).resolve()
    target_dir = (base_root / payload.service_name).resolve()
    if base_root not in target_dir.parents:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid template output path.")

    target_dir.mkdir(parents=True, exist_ok=True)
    files_content: dict[str, str] = {
        "README.md": f"# {payload.service_name}\n\nGenerated from `{tmpl['template_id']}` v{tmpl['version']}.\nOwner: {payload.team_owner}\n",
        ".env.example": "APP_ENV=development\nPORT=8000\n# Configure secrets via DEPLOYFLOW environment secrets.\n",
        "Dockerfile": "FROM python:3.12-slim\nRUN useradd -m appuser\nUSER appuser\nWORKDIR /app\nCOPY . .\n",
        "deployflow.yaml": f"service: {payload.service_name}\ntemplate: {tmpl['template_id']}\nversion: '{tmpl['version']}'\n",
    }
    written_files: list[str] = []
    for rel_name, content in files_content.items():
        fpath = (target_dir / rel_name).resolve()
        if target_dir not in fpath.parents:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Path traversal blocked.")
        fpath.write_text(content, encoding="utf-8")
        written_files.append(rel_name)

    service = create_service(
        db,
        organization_id=organization_id,
        payload=ServiceCatalogCreateRequest(
            name=payload.service_name,
            description=f"Generated from {tmpl['name']} v{tmpl['version']}",
            team_owner=payload.team_owner,
            technical_owner=payload.technical_owner,
            lifecycle_status="experimental",
            language=tmpl["language"],
            framework=tmpl["framework"],
            criticality="tier2",
            docs_available=True,
            metadata_json={"template_id": tmpl["template_id"], "template_version": tmpl["version"]},
        ),
        actor=actor,
        ip_address=ip_address,
    )

    gh_status = "simulated_local_only" if payload.create_github_repo else "not_requested"
    return {
        "service": service,
        "template_id": tmpl["template_id"],
        "template_version": tmpl["version"],
        "generated_files": written_files,
        "output_directory": str(target_dir.relative_to(Path(PROJECT_ROOT))),
        "github_repo_status": gh_status,
        "secrets_embedded": False,
    }
