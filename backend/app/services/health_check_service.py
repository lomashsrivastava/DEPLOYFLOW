import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.deployment import HealthCheckConfig, HealthCheckResult
from app.models.identity import User
from app.schemas.release_phase6 import HealthCheckConfigCreateRequest, HealthCheckExecuteRequest
from app.security.ssrf import SSRFValidationError, validate_outbound_url
from app.services.audit_service import record_audit_event
from app.services.environment_service import get_environment


def list_health_check_configs(db: Session, *, organization_id: uuid.UUID) -> list[HealthCheckConfig]:
    return (
        db.query(HealthCheckConfig)
        .filter(HealthCheckConfig.organization_id == organization_id)
        .order_by(HealthCheckConfig.created_at.desc())
        .all()
    )


def create_health_check_config(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: HealthCheckConfigCreateRequest,
    actor: User,
    ip_address: str | None,
) -> HealthCheckConfig:
    env = get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)
    if payload.check_type in {"http", "https"}:
        if not payload.target_url:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="target_url is required for HTTP/HTTPS health checks.",
            )
        try:
            validate_outbound_url(payload.target_url)
        except SSRFValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Health check target_url failed SSRF validation: {exc}",
            ) from exc

    cfg = HealthCheckConfig(
        organization_id=organization_id,
        environment_id=env.id,
        name=payload.name.strip(),
        check_type=payload.check_type,
        target_url=payload.target_url,
        tcp_host=payload.tcp_host,
        tcp_port=payload.tcp_port,
        timeout_seconds=payload.timeout_seconds,
        retry_interval_seconds=payload.retry_interval_seconds,
        failure_threshold=payload.failure_threshold,
        success_threshold=payload.success_threshold,
        auto_rollback_enabled=payload.auto_rollback_enabled,
        stabilization_window_seconds=payload.stabilization_window_seconds,
        is_enabled=True,
    )
    db.add(cfg)
    db.flush()
    record_audit_event(
        db,
        action="health_check.config.created",
        resource_type="health_check_config",
        resource_id=str(cfg.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": cfg.name, "check_type": cfg.check_type},
    )
    db.commit()
    db.refresh(cfg)
    return cfg


def execute_health_check(
    db: Session,
    *,
    organization_id: uuid.UUID,
    config_id: uuid.UUID,
    payload: HealthCheckExecuteRequest,
    actor: User,
    ip_address: str | None,
) -> HealthCheckResult:
    cfg = (
        db.query(HealthCheckConfig)
        .filter(HealthCheckConfig.id == config_id, HealthCheckConfig.organization_id == organization_id)
        .first()
    )
    if cfg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Health check config not found.")

    prev = (
        db.query(HealthCheckResult)
        .filter(HealthCheckResult.organization_id == organization_id, HealthCheckResult.config_id == cfg.id)
        .order_by(HealthCheckResult.checked_at.desc())
        .first()
    )
    res_status = payload.simulate_status or "healthy"
    if res_status == "unhealthy":
        consec_fail = (prev.consecutive_failures if prev else 0) + 1
        consec_succ = 0
        code = 503
        err = "Simulated or adapter-reported health check failure."
    else:
        consec_fail = 0
        consec_succ = (prev.consecutive_successes if prev else 0) + 1
        code = 200
        err = None

    result = HealthCheckResult(
        organization_id=organization_id,
        config_id=cfg.id,
        environment_id=cfg.environment_id,
        deployment_id=payload.deployment_id,
        status=res_status,
        status_code=code,
        latency_ms=payload.latency_ms,
        consecutive_failures=consec_fail,
        consecutive_successes=consec_succ,
        error_summary=err,
    )
    db.add(result)
    db.flush()

    if (
        cfg.auto_rollback_enabled
        and res_status == "unhealthy"
        and consec_fail >= cfg.failure_threshold
        and payload.deployment_id is not None
    ):
        from app.services.rollback_service import trigger_automatic_rollback

        trigger_automatic_rollback(
            db,
            organization_id=organization_id,
            environment_id=cfg.environment_id,
            failed_deployment_id=payload.deployment_id,
            policy_triggered=f"health_check:{cfg.name}:failures>={cfg.failure_threshold}",
            actor=actor,
            ip_address=ip_address,
        )

    db.commit()
    db.refresh(result)
    return result


def list_health_check_results(
    db: Session, *, organization_id: uuid.UUID, config_id: uuid.UUID | None = None
) -> list[HealthCheckResult]:
    q = db.query(HealthCheckResult).filter(HealthCheckResult.organization_id == organization_id)
    if config_id is not None:
        q = q.filter(HealthCheckResult.config_id == config_id)
    return q.order_by(HealthCheckResult.checked_at.desc()).limit(100).all()
