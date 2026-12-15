# DEPLOYFLOW — Docker Build & Test Report

**Date:** 2026-12-15

## 1. Compose & Image Build Results
- `docker compose -f docker-compose.prod.yml config --quiet`: **PASS**
- `deployflow-backend:latest` (`backend/Dockerfile`): **BUILT** (multi-stage `python:3.12-slim`, non-root `uid=999(deployflow)`, dynamic `${PORT:-8000}`, `/api/v1/health` `HEALTHCHECK`).
- `deployflow-frontend:latest` (`frontend/Dockerfile`): **BUILT** (multi-stage `node:24-alpine` → `nginxinc/nginx-unprivileged:1.27-alpine`, non-root `uid=101(nginx)`, port `8080`, SPA fallback).

## 2. Container Verification
- `docker run --rm --entrypoint id deployflow-backend:latest` → `uid=999(deployflow) gid=999(deployflow)`
- `docker run --rm --entrypoint id deployflow-frontend:latest` → `uid=101(nginx) gid=101(nginx)`
- `docker run --rm --entrypoint python deployflow-backend:latest -c "from app.workers.celery_app import celery_app; print('CELERY_OK', list(celery_app.conf.beat_schedule.keys()))"` → `CELERY_OK ['cleanup-expired-previews-every-5m']`
- `docker ps` (`core` profile): `deployflow-postgres` & `deployflow-redis` healthy.
