# DEPLOYFLOW — Render Deployment Configuration

- **GitHub Repository:** `https://github.com/lomashsrivastava/DEPLOYFLOW`
- **Branch:** `release/v1.0.0`

## Services to Create on Render

1. **Render PostgreSQL** (`deployflow-postgres`) — Managed PostgreSQL 16.
2. **Render Key Value / Redis** (`deployflow-redis`) — Internal Redis URL (`REDIS_URL`).
3. **Web Service (`deployflow-api`):**
   - **Root Directory:** `backend`
   - **Runtime:** Docker (`backend/Dockerfile`)
   - **Start Command:** (uses `Dockerfile` `CMD`: `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers`)
   - **Health Check Path:** `/api/v1/health`
   - **Pre-Deploy / Release Command:** `alembic -c alembic.ini upgrade head`
4. **Background Worker (`deployflow-worker`):**
   - **Root Directory:** `backend`
   - **Runtime:** Docker (`backend/Dockerfile`)
   - **Start Command:** `celery -A app.workers.celery_app worker --loglevel=info --concurrency=1`
   - **Plan Note:** Render Background Workers require a paid plan (not available on Render Free).
5. **Scheduler (`deployflow-beat`, optional if not running `-B` on worker):**
   - **Start Command:** `celery -A app.workers.celery_app beat --loglevel=info`
   - **Note:** Run only **1** Beat instance to prevent duplicate 5-minute preview TTL schedules.

## Plan Limitations
Render Free web services spin down after inactivity and do not support always-on Background Workers. Use a Starter+ paid plan for production API + Celery worker/Beat.

## Celery Deployment, Redis & Graceful Shutdown
- **Independent API Service:** `deployflow-api` serves HTTP traffic independently and does not require a running Celery worker to handle synchronous API requests.
- **Worker & Single-Instance Beat:** Deploy `deployflow-worker` with `--concurrency=1` (or scaled to memory budget) and **at most 1** `deployflow-beat` instance so `cleanup-expired-previews-every-5m` (`300s`) does not enqueue duplicate runs.
- **Redis & Task Failure Behavior:** Both broker and result backend use `REDIS_URL`. If Redis is temporarily unreachable, Celery retries broker connection on startup; `/api/v1/readiness-report` surfaces `scheduler` / Redis health without crashing the API.
- **Health Checks & Graceful Shutdown:** `deployflow-api` exposes `/api/v1/health` and handles `SIGTERM` via `uvicorn` graceful shutdown. `celery worker` handles `SIGTERM` with warm shutdown (finishing in-flight tasks before exiting).

## Production PostgreSQL Backup & Recovery Readiness
- **Backup Procedure:** Use Render Managed PostgreSQL automated backups or run `pg_dump -Fc --no-owner --no-acl "$DATABASE_URL" -f deployflow_$(date -u +%Y%m%dT%H%M%SZ).dump`.
- **Encrypted / Off-Host Storage:** Encrypt local dumps before off-host upload (e.g., `age` / GPG / KMS-encrypted S3 or GCS bucket); never store unencrypted dumps in Git or public buckets.
- **Retention Recommendations:** Retain daily snapshots for 7–30 days and weekly snapshots for 90 days.
- **Restore & Verification:** Restore into an isolated target database first (`pg_restore --clean --if-exists -d "$TARGET_DB_URL" <dump>`), run `alembic -c alembic.ini current`, and verify row counts before promoting.
- **Limitations:** Local `PROJECT_ROOT/backups/` dumps are single-host only and are not automatically replicated offsite.
