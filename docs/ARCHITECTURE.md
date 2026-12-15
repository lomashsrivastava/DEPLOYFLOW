# DEPLOYFLOW — System Architecture (Phases 1–10)

- **Backend**: FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic (`35124f6f5632`, 43 PostgreSQL tables) + Redis 7 + Celery.
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + Lucide icons.
- **Multi-Tenancy**: Composite `UNIQUE(id, organization_id)` and composite foreign keys across all tenant-owned tables, paired with server-side `require_org_role` RBAC dependencies.
- **Execution & Workers**: GitHub Actions for CI workflows; bounded sequential workers (`Semaphore(1)`) for Docker Buildx, Terraform workspaces, and security scanners.
- **Observability & DevSecOps**: Correlation middleware (`X-Correlation-ID`, `X-Trace-ID`, `X-Span-ID`), Prometheus exposition, redacted logs, SLO error budgets, and server-side security gates on release promotion.
