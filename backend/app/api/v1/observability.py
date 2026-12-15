import uuid

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.schemas.observability_phase9 import (
    AlertEventResponse,
    AlertFireRequest,
    AlertRuleCreateRequest,
    AlertRuleResponse,
    LogIngestRequest,
    LogResponse,
    SLOCreateRequest,
    SLOResponse,
)
from app.services import observability_service

router = APIRouter(prefix="/observability", tags=["observability-and-slos"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/metrics")
def get_metrics_json(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> dict:
    return observability_service.collect_metrics_summary(db, organization_id=ctx.organization.id)


@router.get("/metrics/prometheus")
def get_prometheus_metrics(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> Response:
    summary = observability_service.collect_metrics_summary(db, organization_id=ctx.organization.id)
    text = observability_service.format_prometheus_text(summary)
    return Response(content=text, media_type="text/plain; version=0.0.4")


@router.get("/logs", response_model=list[LogResponse])
def list_logs(
    service_name: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    correlation_id: str | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[LogResponse]:
    items = observability_service.list_logs(
        db,
        organization_id=ctx.organization.id,
        service_name=service_name,
        severity=severity,
        correlation_id=correlation_id,
    )
    return [LogResponse.model_validate(i) for i in items]


@router.post("/logs", response_model=LogResponse, status_code=status.HTTP_201_CREATED)
def ingest_log(
    payload: LogIngestRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> LogResponse:
    corr_id = getattr(request.state, "correlation_id", uuid.uuid4().hex)
    trace_id = getattr(request.state, "trace_id", uuid.uuid4().hex)
    row = observability_service.ingest_log(
        db,
        organization_id=ctx.organization.id,
        payload=payload,
        default_corr_id=corr_id,
        default_trace_id=trace_id,
    )
    return LogResponse.model_validate(row)


@router.get("/traces")
def list_traces(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[dict]:
    logs = observability_service.list_logs(db, organization_id=ctx.organization.id)
    seen: dict[str, dict] = {}
    for l in logs:
        tid = l.trace_id or l.correlation_id
        if tid not in seen:
            seen[tid] = {
                "trace_id": tid,
                "correlation_id": l.correlation_id,
                "services": set(),
                "span_count": 0,
                "latest_at": l.created_at.isoformat(),
            }
        seen[tid]["services"].add(l.service_name)
        seen[tid]["span_count"] += 1
    return [
        {**v, "services": sorted(v["services"])}
        for v in seen.values()
    ]


@router.get("/alerts/rules", response_model=list[AlertRuleResponse])
def list_alert_rules(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[AlertRuleResponse]:
    return [
        AlertRuleResponse.model_validate(r)
        for r in observability_service.list_alert_rules(db, organization_id=ctx.organization.id)
    ]


@router.post("/alerts/rules", response_model=AlertRuleResponse, status_code=status.HTTP_201_CREATED)
def create_alert_rule(
    payload: AlertRuleCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> AlertRuleResponse:
    r = observability_service.create_alert_rule(
        db,
        organization_id=ctx.organization.id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return AlertRuleResponse.model_validate(r)


@router.get("/alerts/events", response_model=list[AlertEventResponse])
def list_alert_events(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[AlertEventResponse]:
    return [
        AlertEventResponse.model_validate(e)
        for e in observability_service.list_alert_events(db, organization_id=ctx.organization.id)
    ]


@router.post("/alerts/fire")
def fire_alert(
    payload: AlertFireRequest,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> dict:
    evt, deduped = observability_service.fire_alert(
        db, organization_id=ctx.organization.id, payload=payload
    )
    return {
        "event": AlertEventResponse.model_validate(evt).model_dump(mode="json"),
        "deduplicated": deduped,
    }


@router.post("/alerts/events/{alert_id}/acknowledge", response_model=AlertEventResponse)
def acknowledge_alert(
    alert_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> AlertEventResponse:
    evt = observability_service.update_alert_status(
        db,
        organization_id=ctx.organization.id,
        alert_id=alert_id,
        new_status="acknowledged",
        actor=ctx.user,
    )
    return AlertEventResponse.model_validate(evt)


@router.post("/alerts/events/{alert_id}/resolve", response_model=AlertEventResponse)
def resolve_alert(
    alert_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> AlertEventResponse:
    evt = observability_service.update_alert_status(
        db,
        organization_id=ctx.organization.id,
        alert_id=alert_id,
        new_status="resolved",
        actor=ctx.user,
    )
    return AlertEventResponse.model_validate(evt)


@router.get("/slos", response_model=list[SLOResponse])
def list_slos(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[SLOResponse]:
    return [
        SLOResponse.model_validate(s)
        for s in observability_service.list_slos(db, organization_id=ctx.organization.id)
    ]


@router.post("/slos", response_model=SLOResponse, status_code=status.HTTP_201_CREATED)
def create_slo(
    payload: SLOCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> SLOResponse:
    s = observability_service.create_or_update_slo(
        db,
        organization_id=ctx.organization.id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return SLOResponse.model_validate(s)
