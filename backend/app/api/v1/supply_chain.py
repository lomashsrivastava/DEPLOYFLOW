import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.supply_chain_phase14 import (
    ArtifactTrustDecisionResponse,
    ArtifactTrustEvaluateRequest,
    ProvenanceGenerateRequest,
    ProvenanceResponse,
)
from app.services import supply_chain_service

router = APIRouter(prefix="/supply-chain", tags=["supply-chain-security"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/provenances", response_model=list[ProvenanceResponse])
def list_provenances(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[ProvenanceResponse]:
    return supply_chain_service.list_provenances(db, organization_id=ctx.organization.id)


@router.post("/images/{image_id}/provenance", response_model=ProvenanceResponse, status_code=status.HTTP_201_CREATED)
def generate_provenance(
    image_id: uuid.UUID,
    payload: ProvenanceGenerateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ProvenanceResponse:
    return supply_chain_service.generate_provenance(
        db,
        organization_id=ctx.organization.id,
        image_id=image_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.post("/images/{image_id}/verify-trust", response_model=ArtifactTrustDecisionResponse)
def verify_artifact_trust(
    image_id: uuid.UUID,
    payload: ArtifactTrustEvaluateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ArtifactTrustDecisionResponse:
    return supply_chain_service.evaluate_artifact_trust(
        db,
        organization_id=ctx.organization.id,
        image_id=image_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
