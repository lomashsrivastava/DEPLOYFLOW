import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.security_phase10 import (
    ImageSignatureResponse,
    ImageSignRequest,
    NotificationPreferenceResponse,
    NotificationPreferenceUpsertRequest,
    NotificationResponse,
    NotificationSendRequest,
    SecurityDashboardResponse,
    SecurityExceptionCreateRequest,
    SecurityExceptionResponse,
    SecurityGateEvaluateRequest,
    SecurityGateEvaluateResponse,
    SecurityPolicyCreateRequest,
    SecurityPolicyResponse,
    SecurityScanResponse,
    SecurityScanRunRequest,
    VulnerabilityResponse,
    VulnerabilityUpdateRequest,
)
from app.services import devsecops_service

router = APIRouter(prefix="/security", tags=["devsecops-and-security-gates"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/dashboard", response_model=SecurityDashboardResponse)
def get_security_dashboard(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> SecurityDashboardResponse:
    return devsecops_service.get_security_dashboard(db, organization_id=ctx.organization.id)


@router.get("/capabilities")
def get_integration_capabilities(
    ctx: OrgContext = Depends(require_org_role("viewer")),
) -> list[dict]:
    return devsecops_service.get_integration_capabilities()


@router.get("/scans", response_model=list[SecurityScanResponse])
def list_scans(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[SecurityScanResponse]:
    return devsecops_service.list_scans(db, organization_id=ctx.organization.id)


@router.post("/scans", response_model=SecurityScanResponse, status_code=status.HTTP_201_CREATED)
def run_scan(
    payload: SecurityScanRunRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> SecurityScanResponse:
    return devsecops_service.run_security_scan(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.get("/vulnerabilities", response_model=list[VulnerabilityResponse])
def list_vulnerabilities(
    severity: str | None = Query(default=None),
    resolution_status: str | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[VulnerabilityResponse]:
    return devsecops_service.list_vulnerabilities(
        db, organization_id=ctx.organization.id, severity=severity, resolution_status=resolution_status
    )


@router.patch("/vulnerabilities/{vulnerability_id}", response_model=VulnerabilityResponse)
def update_vulnerability(
    vulnerability_id: uuid.UUID,
    payload: VulnerabilityUpdateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> VulnerabilityResponse:
    return devsecops_service.update_vulnerability(
        db,
        organization_id=ctx.organization.id,
        vulnerability_id=vulnerability_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.get("/policies", response_model=list[SecurityPolicyResponse])
def list_policies(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[SecurityPolicyResponse]:
    return devsecops_service.list_policies(db, organization_id=ctx.organization.id)


@router.post("/policies", response_model=SecurityPolicyResponse, status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: SecurityPolicyCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> SecurityPolicyResponse:
    return devsecops_service.create_policy(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.get("/exceptions", response_model=list[SecurityExceptionResponse])
def list_exceptions(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[SecurityExceptionResponse]:
    return devsecops_service.list_exceptions(db, organization_id=ctx.organization.id)


@router.post("/exceptions", response_model=SecurityExceptionResponse, status_code=status.HTTP_201_CREATED)
def create_exception(
    payload: SecurityExceptionCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> SecurityExceptionResponse:
    return devsecops_service.create_exception(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.post("/images/{image_id}/sign", response_model=ImageSignatureResponse, status_code=status.HTTP_201_CREATED)
def sign_image(
    image_id: uuid.UUID,
    payload: ImageSignRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> ImageSignatureResponse:
    return devsecops_service.sign_image(
        db,
        organization_id=ctx.organization.id,
        image_id=image_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.get("/images/{image_id}/verify", response_model=ImageSignatureResponse | None)
def verify_image(
    image_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> ImageSignatureResponse | None:
    return devsecops_service.verify_image_signature(db, organization_id=ctx.organization.id, image_id=image_id)


@router.post("/gates/evaluate", response_model=SecurityGateEvaluateResponse)
def evaluate_gate(
    payload: SecurityGateEvaluateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> SecurityGateEvaluateResponse:
    return devsecops_service.evaluate_security_gate(
        db,
        organization_id=ctx.organization.id,
        environment_id=payload.environment_id,
        image_id=payload.image_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
        raise_on_block=False,
    )


@router.get("/notifications", response_model=list[NotificationResponse])
def list_notifications(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[NotificationResponse]:
    return devsecops_service.list_notifications(db, organization_id=ctx.organization.id)


@router.post("/notifications", response_model=NotificationResponse, status_code=status.HTTP_201_CREATED)
def send_notification(
    payload: NotificationSendRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    return devsecops_service.send_notification(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )


@router.get("/notification-preferences", response_model=list[NotificationPreferenceResponse])
def list_notification_preferences(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[NotificationPreferenceResponse]:
    return devsecops_service.list_notification_preferences(db, organization_id=ctx.organization.id)


@router.put("/notification-preferences", response_model=NotificationPreferenceResponse)
def upsert_notification_preference(
    payload: NotificationPreferenceUpsertRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    return devsecops_service.upsert_notification_preference(
        db, organization_id=ctx.organization.id, payload=payload, actor=ctx.user, ip_address=_client_ip(request)
    )
