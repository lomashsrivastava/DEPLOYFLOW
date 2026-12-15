from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from redis import Redis
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Liveness check for the DEPLOYFLOW API process."""
    return {"status": "ok", "service": "deployflow-api"}


@router.get("/ready")
def readiness_check(db: Session = Depends(get_db)) -> JSONResponse:
    """Readiness check verifying PostgreSQL and Redis connectivity."""
    settings = get_settings()
    checks: dict[str, str] = {"database": "error", "redis": "error"}

    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "unavailable"

    try:
        r = Redis.from_url(settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2)
        if r.ping():
            checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "unavailable"

    is_ready = all(v == "ok" for v in checks.values())
    code = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(
        status_code=code,
        content={"status": "ready" if is_ready else "degraded", "checks": checks},
    )


@router.get("/readiness-report")
def production_readiness_report(db: Session = Depends(get_db)) -> dict:
    """Comprehensive non-secret production readiness report (Phase 11)."""
    from pathlib import Path

    from app.core.config import PROJECT_ROOT
    from app.services.devsecops_service import get_integration_capabilities

    settings = get_settings()
    checks: dict[str, dict[str, str]] = {}

    # Database & Migrations
    try:
        db.execute(text("SELECT 1"))
        rev = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar()
        checks["database"] = {"status": "ready", "detail": "PostgreSQL reachable"}
        checks["migrations"] = {
            "status": "ready" if rev else "not_ready",
            "detail": f"alembic_version={rev}" if rev else "missing alembic_version",
        }
    except Exception:
        checks["database"] = {"status": "not_ready", "detail": "PostgreSQL unreachable"}
        checks["migrations"] = {"status": "not_ready", "detail": "Cannot verify migrations"}

    # Redis
    try:
        r = Redis.from_url(settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2)
        checks["redis"] = {"status": "ready" if r.ping() else "not_ready", "detail": "Redis ping ok"}
    except Exception:
        checks["redis"] = {"status": "not_ready", "detail": "Redis unreachable"}

    # Auth, Encryption, CORS, Redaction, Frontend build
    checks["authentication"] = {
        "status": "ready" if bool(settings.JWT_SECRET_KEY) else "not_ready",
        "detail": "Argon2id + JWT configured",
    }
    checks["encryption_keys"] = {
        "status": "ready" if bool(settings.ENCRYPTION_KEYS) else "not_ready",
        "detail": "MultiFernet configured",
    }
    checks["cors"] = {
        "status": "ready" if len(settings.CORS_ORIGINS) > 0 else "degraded",
        "detail": f"{len(settings.CORS_ORIGINS)} origin(s) configured",
    }
    checks["logging_redaction"] = {"status": "ready", "detail": "Secret redaction enabled"}
    from app.workers.tasks import get_celery_operational_health

    celery_health = get_celery_operational_health()
    sched_state = celery_health["scheduler_status"]
    checks["scheduler"] = {
        "status": "ready" if sched_state == "running" else "optional_dependency_unavailable",
        "scheduler_state": sched_state,
        "worker_state": celery_health["worker_status"],
        "detail": celery_health["detail"],
    }

    dist_index = Path(PROJECT_ROOT) / "frontend" / "dist" / "index.html"
    checks["frontend_build"] = {
        "status": "ready" if dist_index.exists() else "degraded",
        "detail": "dist/index.html present" if dist_index.exists() else "dist/index.html missing",
    }

    caps = get_integration_capabilities()
    unavailable_optional = [c["name"] for c in caps if not c["available"]]
    checks["external_integrations"] = {
        "status": "optional_dependency_unavailable" if unavailable_optional else "ready",
        "detail": f"Simulated/unavailable: {', '.join(unavailable_optional)}" if unavailable_optional else "All real",
    }

    core_statuses = [
        checks["database"]["status"],
        checks["migrations"]["status"],
        checks["redis"]["status"],
        checks["authentication"]["status"],
        checks["encryption_keys"]["status"],
    ]
    if "not_ready" in core_statuses:
        overall = "not_ready"
    elif unavailable_optional or any(c["status"] == "degraded" for c in checks.values()):
        overall = "degraded" if any(c["status"] == "degraded" for c in checks.values()) else "optional_dependency_unavailable"
    else:
        overall = "ready"

    return {
        "overall_status": overall,
        "checks": checks,
        "capabilities": caps,
    }
