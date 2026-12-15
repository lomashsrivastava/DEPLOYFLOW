import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.kubernetes_phase8 import (
    ClusterCreateRequest,
    ClusterResponse,
    ClusterUpdateRequest,
    HelmReleaseCreateRequest,
    HelmReleaseResponse,
    KubernetesDeploymentResponse,
    ManifestValidateRequest,
    MultiClusterDeployRequest,
)
from app.services import kubernetes_service

router = APIRouter(prefix="/k8s", tags=["kubernetes-and-helm"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/clusters", response_model=list[ClusterResponse])
def list_clusters(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[ClusterResponse]:
    return kubernetes_service.list_clusters(db, organization_id=ctx.organization.id)


@router.post("/clusters", response_model=ClusterResponse, status_code=status.HTTP_201_CREATED)
def register_cluster(
    payload: ClusterCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> ClusterResponse:
    return kubernetes_service.register_cluster(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.patch("/clusters/{cluster_id}", response_model=ClusterResponse)
def update_cluster(
    cluster_id: uuid.UUID,
    payload: ClusterUpdateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> ClusterResponse:
    return kubernetes_service.update_cluster(
        db,
        organization_id=ctx.organization.id,
        cluster_id=cluster_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.post("/clusters/{cluster_id}/validate", response_model=ClusterResponse)
def validate_cluster(
    cluster_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ClusterResponse:
    return kubernetes_service.validate_cluster_connection(
        db, organization_id=ctx.organization.id, cluster_id=cluster_id, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/clusters/{cluster_id}/revoke", response_model=ClusterResponse)
def revoke_cluster(
    cluster_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> ClusterResponse:
    return kubernetes_service.revoke_cluster_credentials(
        db, organization_id=ctx.organization.id, cluster_id=cluster_id, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/manifests/validate")
def validate_manifest(
    payload: ManifestValidateRequest,
    ctx: OrgContext = Depends(require_org_role("developer")),
) -> dict:
    return kubernetes_service.validate_k8s_manifest(
        payload.manifest_yaml, allowed_namespaces=payload.allowed_namespaces
    )


@router.get("/helm/releases", response_model=list[HelmReleaseResponse])
def list_helm_releases(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[HelmReleaseResponse]:
    return kubernetes_service.list_helm_releases(db, organization_id=ctx.organization.id)


@router.post("/helm/releases", response_model=HelmReleaseResponse, status_code=status.HTTP_201_CREATED)
def install_helm_release(
    payload: HelmReleaseCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> HelmReleaseResponse:
    return kubernetes_service.install_helm_release(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/helm/releases/{release_id}/upgrade", response_model=HelmReleaseResponse)
def upgrade_helm_release(
    release_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> HelmReleaseResponse:
    return kubernetes_service.upgrade_or_rollback_helm_release(
        db,
        organization_id=ctx.organization.id,
        release_id=release_id,
        action="upgrade",
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.post("/helm/releases/{release_id}/rollback", response_model=HelmReleaseResponse)
def rollback_helm_release(
    release_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> HelmReleaseResponse:
    return kubernetes_service.upgrade_or_rollback_helm_release(
        db,
        organization_id=ctx.organization.id,
        release_id=release_id,
        action="rollback",
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.get("/deployments", response_model=list[KubernetesDeploymentResponse])
def list_k8s_deployments(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[KubernetesDeploymentResponse]:
    return kubernetes_service.list_k8s_deployments(db, organization_id=ctx.organization.id)


@router.post("/deployments", response_model=list[KubernetesDeploymentResponse], status_code=status.HTTP_201_CREATED)
def deploy_multi_cluster(
    payload: MultiClusterDeployRequest,
    request: Request,
    simulate_unhealthy_cluster_id: uuid.UUID | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> list[KubernetesDeploymentResponse]:
    return kubernetes_service.deploy_multi_cluster(
        db,
        organization_id=ctx.organization.id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
        simulate_unhealthy_cluster_id=simulate_unhealthy_cluster_id,
    )
