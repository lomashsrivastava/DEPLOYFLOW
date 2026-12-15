# DEPLOYFLOW — Operations Runbook

## Health & Readiness Checks
- Liveness: `GET /api/v1/health`
- Core Readiness: `GET /api/v1/ready`
- Full Readiness & Capability Report: `GET /api/v1/readiness-report`
- Prometheus Metrics: `GET /api/v1/observability/metrics/prometheus`

## Worker & Scheduler Operations
- Start optional worker + Beat locally:
  ```powershell
  cd backend
  ..\.venv\Scripts\celery.exe -A app.workers.celery_app worker -B --loglevel=info --concurrency=1
  ```
- Inspect scheduler state via `/api/v1/readiness-report` (`checks.scheduler.scheduler_state`: `configured`, `running`, `stale`, `unavailable`).
