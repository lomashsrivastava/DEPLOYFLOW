import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.models.deployment import ContainerImage, Deployment, RollbackRecord
from app.models.identity import User
from app.models.observability import AlertEvent, AlertRule, ObservabilityLog, SLODefinition
from app.models.pipeline import PipelineExecution
from app.schemas.observability_phase9 import (
    AlertFireRequest,
    AlertRuleCreateRequest,
    LogIngestRequest,
    SLOCreateRequest,
)
from app.services.audit_service import record_audit_event


def collect_metrics_summary(db: Session, *, organization_id: uuid.UUID) -> dict[str, Any]:
    total_execs = db.query(PipelineExecution).filter(PipelineExecution.organization_id == organization_id).count()
    success_execs = (
        db.query(PipelineExecution)
        .filter(PipelineExecution.organization_id == organization_id, PipelineExecution.status == "success")
        .count()
    )
    total_builds = db.query(ContainerImage).filter(ContainerImage.organization_id == organization_id).count()
    verified_builds = (
        db.query(ContainerImage)
        .filter(ContainerImage.organization_id == organization_id, ContainerImage.digest_verified.is_(True))
        .count()
    )
    total_deps = db.query(Deployment).filter(Deployment.organization_id == organization_id).count()
    success_deps = (
        db.query(Deployment)
        .filter(Deployment.organization_id == organization_id, Deployment.status == "succeeded")
        .count()
    )
    rollbacks = db.query(RollbackRecord).filter(RollbackRecord.organization_id == organization_id).count()
    firing_alerts = (
        db.query(AlertEvent)
        .filter(AlertEvent.organization_id == organization_id, AlertEvent.status == "firing")
        .count()
    )

    return {
        "pipeline_executions_total": total_execs,
        "pipeline_success_rate": round((success_execs / total_execs) * 100, 2) if total_execs else 100.0,
        "builds_total": total_builds,
        "builds_verified_total": verified_builds,
        "deployments_total": total_deps,
        "deployment_success_rate": round((success_deps / total_deps) * 100, 2) if total_deps else 100.0,
        "rollbacks_total": rollbacks,
        "alerts_firing_total": firing_alerts,
    }


def format_prometheus_text(summary: dict[str, Any]) -> str:
    """Bounded-cardinality Prometheus exposition format (no user/repo IDs in labels)."""
    lines = [
        "# HELP deployflow_pipeline_executions_total Total pipeline executions",
        "# TYPE deployflow_pipeline_executions_total gauge",
        f"deployflow_pipeline_executions_total {summary['pipeline_executions_total']}",
        "# HELP deployflow_builds_total Total container builds",
        "# TYPE deployflow_builds_total gauge",
        f"deployflow_builds_total {summary['builds_total']}",
        "# HELP deployflow_deployments_total Total deployments",
        "# TYPE deployflow_deployments_total gauge",
        f"deployflow_deployments_total {summary['deployments_total']}",
        "# HELP deployflow_rollbacks_total Total rollbacks",
        "# TYPE deployflow_rollbacks_total gauge",
        f"deployflow_rollbacks_total {summary['rollbacks_total']}",
        "# HELP deployflow_alerts_firing_total Currently firing alerts",
        "# TYPE deployflow_alerts_firing_total gauge",
        f"deployflow_alerts_firing_total {summary['alerts_firing_total']}",
    ]
    return "\n".join(lines) + "\n"


def ingest_log(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: LogIngestRequest,
    default_corr_id: str,
    default_trace_id: str,
) -> ObservabilityLog:
    row = ObservabilityLog(
        organization_id=organization_id,
        correlation_id=payload.correlation_id or default_corr_id,
        trace_id=payload.trace_id or default_trace_id,
        span_id=uuid.uuid4().hex[:16],
        service_name=payload.service_name.strip(),
        severity=payload.severity,
        message=redact_secrets(payload.message),
        execution_id=payload.execution_id,
        deployment_id=payload.deployment_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_logs(
    db: Session,
    *,
    organization_id: uuid.UUID,
    service_name: str | None = None,
    severity: str | None = None,
    correlation_id: str | None = None,
) -> list[ObservabilityLog]:
    q = db.query(ObservabilityLog).filter(ObservabilityLog.organization_id == organization_id)
    if service_name:
        q = q.filter(ObservabilityLog.service_name == service_name)
    if severity:
        q = q.filter(ObservabilityLog.severity == severity)
    if correlation_id:
        q = q.filter(ObservabilityLog.correlation_id == correlation_id)
    return q.order_by(ObservabilityLog.created_at.desc()).limit(200).all()


def create_alert_rule(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: AlertRuleCreateRequest,
    actor: User,
    ip_address: str | None,
) -> AlertRule:
    rule = AlertRule(
        organization_id=organization_id,
        name=payload.name.strip(),
        event_type=payload.event_type.strip(),
        severity=payload.severity,
        channel=payload.channel,
        destination=payload.destination.strip(),
        created_by=actor.id,
    )
    db.add(rule)
    db.flush()
    record_audit_event(
        db,
        action="observability.alert_rule.created",
        resource_type="alert_rule",
        resource_id=str(rule.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": rule.name, "event_type": rule.event_type, "channel": rule.channel},
    )
    db.commit()
    db.refresh(rule)
    return rule


def list_alert_rules(db: Session, *, organization_id: uuid.UUID) -> list[AlertRule]:
    return (
        db.query(AlertRule)
        .filter(AlertRule.organization_id == organization_id)
        .order_by(AlertRule.created_at.desc())
        .all()
    )


def fire_alert(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: AlertFireRequest,
) -> tuple[AlertEvent, bool]:
    existing = (
        db.query(AlertEvent)
        .filter(
            AlertEvent.organization_id == organization_id,
            AlertEvent.dedup_key == payload.dedup_key,
            AlertEvent.status == "firing",
        )
        .first()
    )
    if existing is not None:
        return existing, True

    evt = AlertEvent(
        organization_id=organization_id,
        rule_id=payload.rule_id,
        event_type=payload.event_type,
        severity=payload.severity,
        title=redact_secrets(payload.title),
        summary=redact_secrets(payload.summary),
        dedup_key=payload.dedup_key,
        status="firing",
    )
    db.add(evt)
    db.commit()
    db.refresh(evt)
    return evt, False


def list_alert_events(db: Session, *, organization_id: uuid.UUID) -> list[AlertEvent]:
    return (
        db.query(AlertEvent)
        .filter(AlertEvent.organization_id == organization_id)
        .order_by(AlertEvent.created_at.desc())
        .limit(100)
        .all()
    )


def update_alert_status(
    db: Session,
    *,
    organization_id: uuid.UUID,
    alert_id: uuid.UUID,
    new_status: str,
    actor: User,
) -> AlertEvent:
    evt = (
        db.query(AlertEvent)
        .filter(AlertEvent.id == alert_id, AlertEvent.organization_id == organization_id)
        .first()
    )
    if evt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert event not found.")
    evt.status = new_status
    if new_status == "acknowledged":
        evt.acknowledged_by = actor.id
    elif new_status == "resolved":
        evt.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(evt)
    return evt


def compute_error_budget(target_pct: float, good: int, total: int) -> tuple[float, bool]:
    if total <= 0:
        return 100.0, False
    actual_pct = (good / total) * 100.0
    allowed_error_pct = max(100.0 - target_pct, 0.001)
    actual_error_pct = max(0.0, 100.0 - actual_pct)
    remaining = max(0.0, round(100.0 - (actual_error_pct / allowed_error_pct) * 100.0, 2))
    return remaining, actual_pct < target_pct


def create_or_update_slo(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: SLOCreateRequest,
    actor: User,
    ip_address: str | None,
) -> SLODefinition:
    remaining, breached = compute_error_budget(
        payload.target_percentage, payload.good_events, payload.total_events
    )
    slo = SLODefinition(
        organization_id=organization_id,
        name=payload.name.strip(),
        service_name=payload.service_name.strip(),
        sli_type=payload.sli_type,
        target_percentage=payload.target_percentage,
        window_days=payload.window_days,
        good_events=payload.good_events,
        total_events=payload.total_events,
        error_budget_remaining=remaining,
        breached=breached,
    )
    db.add(slo)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="SLO with this name already exists.")

    record_audit_event(
        db,
        action="observability.slo.created",
        resource_type="slo_definition",
        resource_id=str(slo.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": slo.name, "error_budget_remaining": remaining, "breached": breached},
    )
    db.commit()
    db.refresh(slo)
    return slo


def list_slos(db: Session, *, organization_id: uuid.UUID) -> list[SLODefinition]:
    return (
        db.query(SLODefinition)
        .filter(SLODefinition.organization_id == organization_id)
        .order_by(SLODefinition.created_at.desc())
        .all()
    )
