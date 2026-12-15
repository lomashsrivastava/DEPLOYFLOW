# DEPLOYFLOW — System Architecture

DEPLOYFLOW is a multi-tenant CI/CD automation, GitOps, DevSecOps, and Internal Developer Platform (IDP) built with:

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic (`f9b07778a95a`), Celery + Redis 7.
- **Database:** PostgreSQL 16 (`70` tables in `public`: `alembic_version` + `69` application tables) with composite tenant foreign keys `(id, organization_id)` enforcing database-level multi-tenant isolation.
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide icons.

## Core Architectural Layers

1. **Identity & Multi-Tenant RBAC (Phase 1):** Argon2id password hashing, short-lived JWT access tokens + SHA-256 hashed refresh tokens with rotation and reuse detection, 4-tier organization RBAC (`owner`, `admin`, `developer`, `viewer`), and immutable `audit_events`.
2. **GitHub Integration & Webhooks (Phase 2 & Batch 2 Closure):** OAuth PKCE (`S256`) with Redis state, `MultiFernet`-encrypted token storage, HMAC-SHA256 webhook verification, `webhook_deliveries` idempotency, and event dispatch to pipelines, GitOps sync, and preview environments.
3. **CI/CD & Build Engine (Phases 3–4):** Safe YAML parser (rejecting anchors/aliases/cycles), deterministic GitHub Actions workflow generation, Docker Buildx worker, `sha-<40>` immutable tagging, GHCR digest verification, and SPDX/CycloneDX SBOMs.
4. **Deployments, Releases & Progressive Delivery (Phases 5–6, 13):** Environment-scoped `MultiFernet` secrets, SSRF-validated deployment targets, row-locked production approvals (preventing self-approval), release promotions/rollbacks, and canary/blue-green/rolling rollouts gated by health telemetry.
5. **Infrastructure, GitOps & Previews (Phases 7–8, 12, 15):** Terraform workspaces/plans/drift, Kubernetes cluster registration & manifest security validation, GitOps desired-state drift detection, and PR-triggered ephemeral previews with fork secret isolation and Celery Beat 5-minute TTL cleanup.
6. **Observability, DevSecOps & Supply Chain (Phases 9–10, 14):** Prometheus `/metrics/prometheus`, correlation/trace headers, redacted logs, alert rules/SLOs, scanner orchestration, blocking security policies, SLSA v1 provenance, and Cosign trust evaluation.
7. **Governance, Analytics, AI & IDP (Phases 16–20):** OPA/local policy enforcement at execution boundaries, Vault secret references, Redis-backed OIDC + JWKS verification, persisted-data DORA & FinOps analytics, deterministic secret-redacted AI failure/risk analysis, Service Catalog with DAG cycle detection & golden-path templates, HTTP security headers, and full `pg_dump`/`pg_restore` backup verification.
