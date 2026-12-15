# DEPLOYFLOW — Production Deployment Guide

**Status:** Infrastructure configuration prepared; **live public hosting not provisioned on this host**.

## 1. Production Stack (`docker-compose.prod.yml`)
- `postgres` (PostgreSQL 16, persistent `./data/postgres`)
- `redis` (Redis 7 AOF, persistent `./data/redis`)
- `backend` (Non-root FastAPI + Uvicorn with `--proxy-headers`)
- `celery-worker` & `celery-beat` (Bounded `--concurrency=1`, 5-minute preview TTL schedule)
- `frontend` (Nginx 1.27 static SPA build)
- `nginx` (Reverse proxy routing `/api/` → `backend:8000` and `/` → `frontend:80` with security headers)

## 2. Deployment Commands
```bash
cp .env.example .env  # Populate unique production secrets
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend alembic -c alembic.ini upgrade head
```

## 3. TLS / HTTPS Termination
Terminate TLS at your cloud load balancer, Caddy, or Certbot-managed Nginx in front of port `80` and enforce HTTPS redirects + HSTS at the TLS edge.
