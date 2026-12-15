from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.ai_phase18 import (
    AIAnalysisResponse,
    DeploymentRiskAssessRequest,
    IncidentSummaryRequest,
    PipelineFailureAnalyzeRequest,
)
from app.services import ai_service

router = APIRouter(prefix="/ai", tags=["ai-devops-intelligence"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/providers")
def list_providers(ctx: OrgContext = Depends(require_org_role("viewer"))) -> list[dict]:
    return ai_service.get_ai_providers_status()


@router.get("/analyses", response_model=list[AIAnalysisResponse])
def list_analyses(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[AIAnalysisResponse]:
    return ai_service.list_analyses(db, organization_id=ctx.organization.id)


@router.post("/pipeline-failures/analyze", response_model=AIAnalysisResponse, status_code=status.HTTP_201_CREATED)
def analyze_pipeline_failure(
    payload: PipelineFailureAnalyzeRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> AIAnalysisResponse:
    return ai_service.analyze_pipeline_failure(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/deployment-risk/assess", response_model=AIAnalysisResponse, status_code=status.HTTP_201_CREATED)
def assess_deployment_risk(
    payload: DeploymentRiskAssessRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> AIAnalysisResponse:
    return ai_service.assess_deployment_risk(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/log-anomalies/detect", response_model=AIAnalysisResponse, status_code=status.HTTP_201_CREATED)
def detect_log_anomalies(
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> AIAnalysisResponse:
    return ai_service.detect_log_anomalies(
        db, organization_id=ctx.organization.id, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/incidents/summarize", response_model=AIAnalysisResponse, status_code=status.HTTP_201_CREATED)
def summarize_incident(
    payload: IncidentSummaryRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> AIAnalysisResponse:
    return ai_service.generate_incident_summary(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )
