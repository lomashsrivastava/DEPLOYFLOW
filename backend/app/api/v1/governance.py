import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.governance_phase16 import (
    GovernanceDecisionResponse,
    GovernanceEvaluateRequest,
    GovernancePolicyCreateRequest,
    GovernancePolicyResponse,
    OIDCAuthStartResponse,
    OIDCCallbackVerifyRequest,
    OIDCProviderCreateRequest,
    OIDCProviderResponse,
    VaultSecretRefCreateRequest,
    VaultSecretRefResponse,
)
from app.services import governance_service

router = APIRouter(prefix="/governance", tags=["enterprise-governance"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/policies", response_model=list[GovernancePolicyResponse])
def list_policies(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[GovernancePolicyResponse]:
    return governance_service.list_governance_policies(db, organization_id=ctx.organization.id)


@router.post("/policies", response_model=GovernancePolicyResponse, status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: GovernancePolicyCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> GovernancePolicyResponse:
    return governance_service.create_governance_policy(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/policies/evaluate", response_model=GovernanceDecisionResponse)
def evaluate_policy(
    payload: GovernanceEvaluateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> GovernanceDecisionResponse:
    return governance_service.evaluate_governance_policy(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.get("/decisions", response_model=list[GovernanceDecisionResponse])
def list_decisions(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[GovernanceDecisionResponse]:
    return governance_service.list_policy_decisions(db, organization_id=ctx.organization.id)


@router.get("/vault/references", response_model=list[VaultSecretRefResponse])
def list_vault_refs(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[VaultSecretRefResponse]:
    return governance_service.list_vault_references(db, organization_id=ctx.organization.id)


@router.post("/vault/references", response_model=VaultSecretRefResponse, status_code=status.HTTP_201_CREATED)
def create_vault_ref(
    payload: VaultSecretRefCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> VaultSecretRefResponse:
    return governance_service.create_vault_reference(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/vault/references/{ref_id}/rotate", response_model=VaultSecretRefResponse)
def rotate_vault_ref(
    ref_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> VaultSecretRefResponse:
    return governance_service.rotate_vault_reference(
        db, organization_id=ctx.organization.id, ref_id=ref_id, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.get("/oidc/providers", response_model=list[OIDCProviderResponse])
def list_oidc_providers(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[OIDCProviderResponse]:
    return governance_service.list_oidc_providers(db, organization_id=ctx.organization.id)


@router.post("/oidc/providers", response_model=OIDCProviderResponse, status_code=status.HTTP_201_CREATED)
def create_oidc_provider(
    payload: OIDCProviderCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> OIDCProviderResponse:
    return governance_service.create_oidc_provider(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/oidc/providers/{provider_id}/start", response_model=OIDCAuthStartResponse)
def start_oidc(
    provider_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> OIDCAuthStartResponse:
    return governance_service.start_oidc_auth(db, organization_id=ctx.organization.id, provider_id=provider_id)


@router.post("/oidc/providers/{provider_id}/verify")
def verify_oidc(
    provider_id: uuid.UUID,
    payload: OIDCCallbackVerifyRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> dict:
    return governance_service.verify_oidc_callback(
        db,
        organization_id=ctx.organization.id,
        provider_id=provider_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
