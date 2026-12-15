# DEPLOYFLOW — Docker Setup Guide

## 1. Local Core Infrastructure (PostgreSQL + Redis)
```powershell
docker compose --profile core up -d --wait
```

## 2. Full Production-Oriented Container Stack (`docker-compose.prod.yml`)
```powershell
cp .env.example .env   # Configure secrets first
docker compose -f docker-compose.prod.yml config --quiet
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend alembic -c alembic.ini upgrade head
```

## 3. Targeted Service Commands
- **View logs:** `docker compose -f docker-compose.prod.yml logs -f backend celery-worker`
- **Stop safely (preserving volumes):** `docker compose -f docker-compose.prod.yml down`
- **Backup PostgreSQL:** `docker exec deployflow-postgres pg_dump -U deployflow -d deployflow -Fc > backups\manual.dump`
- **Restore to isolated DB:** Use `app.services.backup_service.verify_isolated_restore(...)`
