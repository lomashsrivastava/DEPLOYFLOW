# DEPLOYFLOW — Docker Architecture

| Service | Image / Base | User | Port | Healthcheck |
|---|---|---|---|---|
| `postgres` | `postgres:16-alpine` | `postgres` | `5432` (internal/local) | `pg_isready` |
| `redis` | `redis:7-alpine` | `redis` | `6379` (internal/local) | `redis-cli ping` |
| `backend` | `python:3.12-slim` (multi-stage) | `deployflow` (non-root) | `${PORT:-8000}` | `GET /api/v1/health` |
| `celery-worker` | `backend` image (`--concurrency=1`) | `deployflow` (non-root) | - | Redis broker |
| `celery-beat` | `backend` image (`beat`) | `deployflow` (non-root) | - | Redis broker |
| `frontend` | `nginxinc/nginx-unprivileged:1.27-alpine` | `101` (non-root) | `8080` | `wget http://127.0.0.1:8080/` |
| `nginx` | `nginx:1.27-alpine` | `nginx` | `80` | Reverse proxy `/api/` & `/` |
