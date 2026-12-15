import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.analytics import FinOpsBudget, FinOpsCostRecord
from app.models.deployment import Deployment, RollbackRecord
from app.models.identity import User
from app.models.pipeline import PipelineExecution
from app.schemas.analytics_phase17 import FinOpsBudgetCreateRequest, FinOpsCostRecordCreateRequest
from app.services.audit_service import record_audit_event
from app.services.environment_service import get_environment


def compute_dora_metrics(
    db: Session, *, organization_id: uuid.UUID, days: int = 30, environment_id: uuid.UUID | None = None
) -> dict[str, Any]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    dep_q = db.query(Deployment).filter(
        Deployment.organization_id == organization_id,
        Deployment.created_at >= cutoff,
    )
    if environment_id is not None:
        dep_q = dep_q.filter(Deployment.environment_id == environment_id)
    deployments = dep_q.all()

    total_deps = len(deployments)
    failed_deps = sum(1 for d in deployments if d.status in {"failed", "partially_succeeded"})
    succeeded_deps = sum(1 for d in deployments if d.status == "succeeded")

    # Lead time from completed pipeline executions (created_at -> finished_at)
    execs = (
        db.query(PipelineExecution)
        .filter(
            PipelineExecution.organization_id == organization_id,
            PipelineExecution.created_at >= cutoff,
            PipelineExecution.finished_at.is_not(None),
        )
        .all()
    )
    lead_times = [
        max(0.0, (e.finished_at - e.created_at).total_seconds() / 60.0)
        for e in execs
        if e.finished_at is not None and e.created_at is not None
    ]

    # MTTR from completed rollback records (created_at -> completed_at)
    rb_q = db.query(RollbackRecord).filter(
        RollbackRecord.organization_id == organization_id,
        RollbackRecord.created_at >= cutoff,
        RollbackRecord.completed_at.is_not(None),
    )
    if environment_id is not None:
        rb_q = rb_q.filter(RollbackRecord.environment_id == environment_id)
    rollbacks = rb_q.all()
    recovery_mins = [
        max(0.0, (r.completed_at - r.created_at).total_seconds() / 60.0)
        for r in rollbacks
        if r.completed_at is not None and r.created_at is not None
    ]

    return {
        "window_days": days,
        "sample_sizes": {
            "deployments": total_deps,
            "pipeline_executions": len(execs),
            "rollbacks": len(rollbacks),
        },
        "data_available": total_deps > 0 or len(execs) > 0,
        "deployment_frequency_per_day": round(succeeded_deps / days, 4) if total_deps > 0 else None,
        "lead_time_minutes_avg": round(sum(lead_times) / len(lead_times), 2) if lead_times else None,
        "change_failure_rate_pct": round((failed_deps / total_deps) * 100.0, 2) if total_deps > 0 else None,
        "mttr_minutes_avg": round(sum(recovery_mins) / len(recovery_mins), 2) if recovery_mins else None,
        "formulas": {
            "deployment_frequency_per_day": "succeeded_deployments / window_days (None when 0 deployments)",
            "lead_time_minutes_avg": "avg(pipeline_execution.finished_at - created_at) in minutes",
            "change_failure_rate_pct": "(failed_or_partial_deployments / total_deployments) * 100",
            "mttr_minutes_avg": "avg(rollback.completed_at - created_at) in minutes",
        },
    }


def create_budget(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: FinOpsBudgetCreateRequest,
    actor: User,
    ip_address: str | None,
) -> FinOpsBudget:
    b = FinOpsBudget(
        organization_id=organization_id,
        name=payload.name.strip(),
        cost_center=payload.cost_center.strip(),
        monthly_limit_usd=payload.monthly_limit_usd,
        alert_threshold_pct=payload.alert_threshold_pct,
        period=payload.period,
    )
    db.add(b)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Budget name already exists.")
    record_audit_event(
        db,
        action="finops.budget.created",
        resource_type="finops_budget",
        resource_id=str(b.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"monthly_limit_usd": b.monthly_limit_usd},
    )
    db.commit()
    db.refresh(b)
    return b


def record_cost(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: FinOpsCostRecordCreateRequest,
    actor: User,
    ip_address: str | None,
) -> FinOpsCostRecord:
    if payload.environment_id is not None:
        get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)
    rec = FinOpsCostRecord(
        organization_id=organization_id,
        environment_id=payload.environment_id,
        provider=payload.provider,
        resource_name=payload.resource_name.strip(),
        cost_center=payload.cost_center.strip(),
        cost_usd=payload.cost_usd,
        cost_type=payload.cost_type,
        cpu_utilization_pct=payload.cpu_utilization_pct,
        memory_utilization_pct=payload.memory_utilization_pct,
    )
    db.add(rec)
    db.flush()
    record_audit_event(
        db,
        action="finops.cost.recorded",
        resource_type="finops_cost_record",
        resource_id=str(rec.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"cost_type": rec.cost_type, "cost_usd": rec.cost_usd},
    )
    db.commit()
    db.refresh(rec)
    return rec


def get_finops_summary(db: Session, *, organization_id: uuid.UUID) -> dict[str, Any]:
    budgets = db.query(FinOpsBudget).filter(FinOpsBudget.organization_id == organization_id).all()
    costs = db.query(FinOpsCostRecord).filter(FinOpsCostRecord.organization_id == organization_id).all()
    total_cost = round(sum(c.cost_usd for c in costs), 2)
    idle_recs = [
        f"Idle candidate '{c.resource_name}' (CPU {c.cpu_utilization_pct}%)"
        for c in costs
        if c.cpu_utilization_pct is not None and c.cpu_utilization_pct < 15.0
    ]
    budget_alerts = [
        f"Budget '{b.name}' exceeded {b.alert_threshold_pct}% threshold"
        for b in budgets
        if total_cost >= (b.monthly_limit_usd * (b.alert_threshold_pct / 100.0))
    ]
    return {
        "data_available": len(costs) > 0,
        "total_cost_usd": total_cost if costs else None,
        "cost_types_present": sorted({c.cost_type for c in costs}),
        "budgets_count": len(budgets),
        "records_count": len(costs),
        "idle_recommendations": idle_recs,
        "budget_alerts": budget_alerts,
    }
