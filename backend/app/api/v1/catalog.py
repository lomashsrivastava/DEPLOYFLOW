import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.catalog_phase19 import (
    GoldenPathGenerateRequest,
    GoldenPathGenerateResponse,
    GoldenPathTemplateInfo,
    ServiceCatalogCreateRequest,
    ServiceCatalogResponse,
    ServiceCatalogUpdateRequest,
    ServiceDependencyCreateRequest,
    ServiceDependencyResponse,
)
from app.services import catalog_service

router = APIRouter(prefix="/catalog", tags=["service-catalog"])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/services", response_model=list[ServiceCatalogResponse])
def list_catalog_services(
    search: str | None = Query(default=None),
    lifecycle_status: str | None = Query(default=None),
    criticality: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[ServiceCatalogResponse]:
    return [
        ServiceCatalogResponse.model_validate(s)
        for s in catalog_service.list_services(
            db,
            organization_id=ctx.organization.id,
            search=search,
            lifecycle_status=lifecycle_status,
            criticality=criticality,
            limit=limit,
            offset=offset,
        )
    ]


@router.post("/services", response_model=ServiceCatalogResponse, status_code=status.HTTP_201_CREATED)
def create_catalog_service(
    payload: ServiceCatalogCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ServiceCatalogResponse:
    row = catalog_service.create_service(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_ip(request)
    )
    return ServiceCatalogResponse.model_validate(row)


@router.get("/services/{service_id}", response_model=ServiceCatalogResponse)
def get_catalog_service(
    service_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> ServiceCatalogResponse:
    row = catalog_service.get_service(db, organization_id=ctx.organization.id, service_id=service_id)
    return ServiceCatalogResponse.model_validate(row)


@router.patch("/services/{service_id}", response_model=ServiceCatalogResponse)
def update_catalog_service(
    service_id: uuid.UUID,
    payload: ServiceCatalogUpdateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ServiceCatalogResponse:
    row = catalog_service.update_service(
        db,
        organization_id=ctx.organization.id,
        service_id=service_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_ip(request),
    )
    return ServiceCatalogResponse.model_validate(row)


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_catalog_service(
    service_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> None:
    catalog_service.delete_service(
        db, organization_id=ctx.organization.id, service_id=service_id, actor=ctx.user, ip_address=_ip(request)
    )


@router.get("/dependencies", response_model=list[ServiceDependencyResponse])
def list_catalog_dependencies(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[ServiceDependencyResponse]:
    return [
        ServiceDependencyResponse.model_validate(d)
        for d in catalog_service.list_dependencies(db, organization_id=ctx.organization.id)
    ]


@router.post("/dependencies", response_model=ServiceDependencyResponse, status_code=status.HTTP_201_CREATED)
def add_catalog_dependency(
    payload: ServiceDependencyCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ServiceDependencyResponse:
    row = catalog_service.add_dependency(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_ip(request)
    )
    return ServiceDependencyResponse.model_validate(row)


@router.get("/templates", response_model=list[GoldenPathTemplateInfo])
def list_golden_path_templates(
    ctx: OrgContext = Depends(require_org_role("viewer")),
) -> list[GoldenPathTemplateInfo]:
    return [GoldenPathTemplateInfo(**t) for t in catalog_service.list_templates()]


@router.post("/templates/generate", response_model=GoldenPathGenerateResponse, status_code=status.HTTP_201_CREATED)
def generate_golden_path_project(
    payload: GoldenPathGenerateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> GoldenPathGenerateResponse:
    res = catalog_service.generate_from_template(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_ip(request)
    )
    return GoldenPathGenerateResponse(
        service=ServiceCatalogResponse.model_validate(res["service"]),
        template_id=res["template_id"],
        template_version=res["template_version"],
        generated_files=res["generated_files"],
        output_directory=res["output_directory"],
        github_repo_status=res["github_repo_status"],
        secrets_embedded=res["secrets_embedded"],
    )
