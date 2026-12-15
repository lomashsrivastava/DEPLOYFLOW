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
