import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.identity import User
from app.models.progressive import (
    ProgressiveDeployment,
    ProgressiveDeploymentStep,
    ProgressiveHealthEvaluation,
    ProgressivePromotion,
    ProgressiveRollbackEvent,
    TrafficAllocation,
)
from app.schemas.progressive_phase13 import (
    ProgressiveCreateRequest,
    ProgressiveHealthEvaluateRequest,
    ProgressivePromoteRequest,
    ProgressiveRollbackRequest,
)
from app.services.audit_service import record_audit_event
from app.services.deployment_orchestration_service import _validate_immutable_image
from app.services.environment_service import get_environment


def _default_steps(strategy: str, custom_steps: list[int] | None) -> list[int]:
    if custom_steps:
        if any(s <= 0 or s > 100 for s in custom_steps) or sorted(custom_steps) != custom_steps:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Rollout steps must be sorted integers between 1 and 100.",
            )
        return custom_steps
    if strategy == "blue_green":
        return [100]
    if strategy == "rolling":
        return [25, 50, 75, 100]
    return [5, 10, 25, 50, 100]


def list_progressive_deployments(db: Session, *, organization_id: uuid.UUID) -> list[ProgressiveDeployment]:
    return (
        db.query(ProgressiveDeployment)
        .filter(ProgressiveDeployment.organization_id == organization_id)
        .order_by(ProgressiveDeployment.created_at.desc())
        .all()
    )


def get_progressive_deployment(
    db: Session, *, organization_id: uuid.UUID, prog_id: uuid.UUID
) -> ProgressiveDeployment:
    dep = (
        db.query(ProgressiveDeployment)
        .filter(ProgressiveDeployment.id == prog_id, ProgressiveDeployment.organization_id == organization_id)
        .first()
    )
    if dep is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Progressive deployment not found.")
    return dep


def create_progressive_deployment(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: ProgressiveCreateRequest,
    actor: User,
    ip_address: str | None,
) -> ProgressiveDeployment:
    env = get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)
    if env.is_archived:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot deploy to archived environment.")
    image = _validate_immutable_image(db, organization_id=organization_id, image_id=payload.image_id)

    from app.services.devsecops_service import evaluate_security_gate

    evaluate_security_gate(
        db,
        organization_id=organization_id,
        environment_id=env.id,
        image_id=image.id,
        actor=actor,
        ip_address=ip_address,
        raise_on_block=True,
    )

    steps = _default_steps(payload.strategy, payload.steps)
    initial_traffic = 0 if payload.strategy == "blue_green" else steps[0]
    dep = ProgressiveDeployment(
        organization_id=organization_id,
        environment_id=env.id,
        release_id=payload.release_id,
        image_id=image.id,
        image_digest=image.digest,
        strategy=payload.strategy,
        steps_json=steps,
        current_step_index=0,
        traffic_percentage=initial_traffic,
        health_status="unknown",
        promotion_status="in_progress",
        approval_required=payload.approval_required or env.requires_approval,
        execution_mode="simulated",
        created_by=actor.id,
    )
    db.add(dep)
    db.flush()

    for idx, pct in enumerate(steps):
        db.add(
            ProgressiveDeploymentStep(
                organization_id=organization_id,
                progressive_deployment_id=dep.id,
                step_index=idx,
                target_percentage=pct,
                status="active" if idx == 0 else "pending",
            )
        )
    db.add(
        TrafficAllocation(
            organization_id=organization_id,
            progressive_deployment_id=dep.id,
            stable_percentage=100 - initial_traffic,
            candidate_percentage=initial_traffic,
            slot="green" if payload.strategy == "blue_green" else payload.strategy,
        )
    )
    record_audit_event(
        db,
        action="progressive.deployment.created",
        resource_type="progressive_deployment",
        resource_id=str(dep.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"strategy": dep.strategy, "steps": steps, "image_digest": image.digest},
    )
    db.commit()
    db.refresh(dep)
    return dep


def evaluate_health(
    db: Session,
    *,
    organization_id: uuid.UUID,
    prog_id: uuid.UUID,
    payload: ProgressiveHealthEvaluateRequest,
    actor: User,
    ip_address: str | None,
) -> ProgressiveHealthEvaluation:
    dep = get_progressive_deployment(db, organization_id=organization_id, prog_id=prog_id)
    telemetry_present = (
        payload.availability_pct is not None
        and payload.error_rate_pct is not None
        and payload.latency_p95_ms is not None
    )

    if not telemetry_present:
        eval_status = "unknown"
        dep.health_status = "unknown"
        reason = "Required telemetry (availability, error_rate, latency_p95) is missing; promotion blocked."
    else:
        failures: list[str] = []
        if payload.availability_pct < payload.min_availability_pct:
            failures.append(f"availability {payload.availability_pct}% < {payload.min_availability_pct}%")
        if payload.error_rate_pct > payload.max_error_rate_pct:
            failures.append(f"error_rate {payload.error_rate_pct}% > {payload.max_error_rate_pct}%")
        if payload.latency_p95_ms > payload.max_latency_p95_ms:
            failures.append(f"latency_p95 {payload.latency_p95_ms}ms > {payload.max_latency_p95_ms}ms")
        if failures:
            eval_status = "failed"
            dep.health_status = "unhealthy"
            reason = "Health evaluation failed: " + "; ".join(failures)
        else:
            eval_status = "passed"
            dep.health_status = "healthy"
            reason = "All progressive health thresholds passed."

    ev = ProgressiveHealthEvaluation(
        organization_id=organization_id,
        progressive_deployment_id=dep.id,
        step_index=dep.current_step_index,
        availability_pct=payload.availability_pct,
        error_rate_pct=payload.error_rate_pct,
        latency_p95_ms=payload.latency_p95_ms,
        telemetry_present=telemetry_present,
        evaluation_status=eval_status,
        reason=reason,
    )
    db.add(ev)
    db.flush()
    record_audit_event(
        db,
        action="progressive.health.evaluated",
        resource_type="progressive_deployment",
        resource_id=str(dep.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"evaluation_status": eval_status, "telemetry_present": telemetry_present},
    )
    db.commit()
    db.refresh(ev)
    return ev


def promote_step(
    db: Session,
    *,
    organization_id: uuid.UUID,
    prog_id: uuid.UUID,
    payload: ProgressivePromoteRequest,
    actor: User,
    ip_address: str | None,
) -> ProgressiveDeployment:
    dep = get_progressive_deployment(db, organization_id=organization_id, prog_id=prog_id)
    if payload.idempotency_key:
        prev = (
            db.query(ProgressivePromotion)
            .filter(
                ProgressivePromotion.organization_id == organization_id,
                ProgressivePromotion.progressive_deployment_id == dep.id,
                ProgressivePromotion.idempotency_key == payload.idempotency_key,
            )
            .first()
        )
        if prev is not None:
            return dep

    if dep.promotion_status in {"paused", "promoted", "rolled_back", "failed"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot promote progressive deployment in status '{dep.promotion_status}'.",
        )
    if dep.health_status != "healthy":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Promotion blocked: current health_status is '{dep.health_status}' (must be 'healthy').",
        )

    from app.services.devsecops_service import evaluate_security_gate

    evaluate_security_gate(
        db,
        organization_id=organization_id,
        environment_id=dep.environment_id,
        image_id=dep.image_id,
        actor=actor,
        ip_address=ip_address,
        raise_on_block=True,
    )

    from_pct = dep.traffic_percentage
    if dep.strategy == "blue_green":
        to_pct = 100
        dep.traffic_percentage = 100
        dep.promotion_status = "promoted"
    else:
        next_idx = dep.current_step_index + 1
        if next_idx >= len(dep.steps_json):
            to_pct = 100
            dep.traffic_percentage = 100
            dep.promotion_status = "promoted"
        else:
            dep.current_step_index = next_idx
            to_pct = dep.steps_json[next_idx]
            dep.traffic_percentage = to_pct
            if to_pct == 100 and next_idx == len(dep.steps_json) - 1:
                dep.promotion_status = "promoted"

    db.add(
        ProgressivePromotion(
            organization_id=organization_id,
            progressive_deployment_id=dep.id,
            from_percentage=from_pct,
            to_percentage=to_pct,
            promoted_by=actor.id,
            idempotency_key=payload.idempotency_key,
        )
    )
    db.add(
        TrafficAllocation(
            organization_id=organization_id,
            progressive_deployment_id=dep.id,
            stable_percentage=100 - to_pct,
            candidate_percentage=to_pct,
            slot="green" if dep.strategy == "blue_green" else dep.strategy,
        )
    )
    record_audit_event(
        db,
        action="progressive.deployment.promoted",
        resource_type="progressive_deployment",
        resource_id=str(dep.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"from_pct": from_pct, "to_pct": to_pct, "status": dep.promotion_status},
    )
    db.commit()
    db.refresh(dep)
    return dep


def pause_or_resume(
    db: Session,
    *,
    organization_id: uuid.UUID,
    prog_id: uuid.UUID,
    pause: bool,
    actor: User,
    ip_address: str | None,
) -> ProgressiveDeployment:
    dep = get_progressive_deployment(db, organization_id=organization_id, prog_id=prog_id)
    if dep.promotion_status in {"promoted", "rolled_back", "failed"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Terminal deployment cannot be paused/resumed.")
    dep.promotion_status = "paused" if pause else "in_progress"
    record_audit_event(
        db,
        action="progressive.deployment.paused" if pause else "progressive.deployment.resumed",
        resource_type="progressive_deployment",
        resource_id=str(dep.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(dep)
    return dep


def rollback_progressive(
    db: Session,
    *,
    organization_id: uuid.UUID,
    prog_id: uuid.UUID,
    payload: ProgressiveRollbackRequest,
    actor: User,
    ip_address: str | None,
) -> ProgressiveDeployment:
    dep = get_progressive_deployment(db, organization_id=organization_id, prog_id=prog_id)
    if payload.idempotency_key:
        prev = (
            db.query(ProgressiveRollbackEvent)
            .filter(
                ProgressiveRollbackEvent.organization_id == organization_id,
                ProgressiveRollbackEvent.progressive_deployment_id == dep.id,
                ProgressiveRollbackEvent.idempotency_key == payload.idempotency_key,
            )
            .first()
        )
        if prev is not None:
            return dep

    dep.traffic_percentage = 0
    dep.promotion_status = "rolled_back"
    db.add(
        ProgressiveRollbackEvent(
            organization_id=organization_id,
            progressive_deployment_id=dep.id,
            reason=payload.reason,
            triggered_by=actor.id,
            idempotency_key=payload.idempotency_key,
            status="succeeded",
        )
    )
    db.add(
        TrafficAllocation(
            organization_id=organization_id,
            progressive_deployment_id=dep.id,
            stable_percentage=100,
            candidate_percentage=0,
            slot="blue" if dep.strategy == "blue_green" else dep.strategy,
        )
    )
    record_audit_event(
        db,
        action="progressive.deployment.rolled_back",
        resource_type="progressive_deployment",
        resource_id=str(dep.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"reason": payload.reason},
    )
    db.commit()
    db.refresh(dep)
    return dep
