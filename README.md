# DEPLOYFLOW

**Enterprise CI/CD Automation and Deployment Management Platform**

All source code, virtual environments (`.venv`), Node dependencies (`frontend/node_modules`), local caches (`.cache/`), and persistent data volumes (`data/`) are contained inside `E:\Workplace\Active Projects\DEPLOYFLOW`.

## Current Status
- **Phase 1**: Complete (23-table PostgreSQL schema, Argon2id/JWT auth, Refresh token rotation, 4-tier RBAC, Core Dashboard).
- **Phase 2**: Complete (GitHub OAuth + PKCE, encrypted token storage, repository discovery/sync, HMAC-SHA256 webhook receiver, `webhook_deliveries` replay protection, Repositories & GitHub UI).
- **Phase 3**: Complete (Safe YAML parser & DAG validation, deterministic GitHub Actions workflow generator, Contents API publication, `workflow_dispatch` execution, `workflow_run`/`workflow_job` sync, SSRF-safe & secret-redacted job logs, Visual Pipeline Builder).
- **Phase 4**: Complete (Controlled Buildx worker, `.dockerignore` baseline & context security, Dockerfile validation, immutable `sha-<40>` tagging, GHCR OCI v2 digest verification, SPDX/CycloneDX SBOM generation, Docker Images & Builds UI).
- **Phase 5**: Complete (Deployment environments, `MultiFernet`-encrypted environment secrets, SSRF-validated deployment targets, row-locked production approval workflows, digest-only multi-target deployment orchestration, redacted logs, Environments/Targets/Approvals/Deployments UI).
- **Phase 6**: Complete (Release management, environment promotions, SSRF-safe health checks, manual & policy-triggered automatic rollbacks).
- **Phase 7**: Complete (Terraform workspaces, HCL policy checks, explicit plan approval & apply, MultiFernet-encrypted state records, drift detection, approved module catalog).
- **Phase 8**: Complete (Kubernetes cluster registration with encrypted credentials, manifest security validator, Helm releases, multi-cluster digest-pinned rollouts).
- **Phase 9**: Complete (Prometheus `/metrics/prometheus`, correlation & trace headers, redacted centralized logs, deduplicated alert rules/events, SLO error budgets, 9 Grafana dashboard definitions).
- **Phase 10**: Complete (Trivy/Gitleaks/Semgrep/Checkov scan orchestration, deduplicated vulnerabilities, blocking security policies & expiring exceptions, Cosign signature/provenance metadata, cooldown-deduplicated notifications, 6 Security UI pages).
- **Phase 11**: Complete (`GET /api/v1/readiness-report`, MVP E2E test suites, operational documentation).
- **Phase 12**: Complete (GitOps applications, immutable commit SHA desired state, drift detection, policy-controlled reconciliation).
- **Phase 13**: Complete (Progressive delivery: rolling, blue-green, and canary rollouts gated by health telemetry and security policies).
- **Phase 14**: Complete (SLSA v1 provenance records, Cosign signer/digest trust verification, `audit`/`warn`/`block` enforcement).
- **Phase 15**: Complete (PR-triggered ephemeral preview environments, fork PR secret isolation, TTL expiration, idempotent cleanup, Celery Beat scheduled TTL cleanup).
- **Phase 16**: Complete (Enterprise Governance: OPA policy evaluation, Vault secret references, OIDC provider configs, Governance UI).
- **Phase 17**: Complete (DORA metrics calculated from persisted records with honest `unavailable` reporting, FinOps budgets & cost tracking, Analytics UI).
- **Phase 18**: Complete (AI DevOps Intelligence: secret-redacted error classification, risk scoring, anomaly detection, AI Intelligence UI).
- **Phase 19**: Complete (Internal Developer Platform: Service Catalog, dependency DAG cycle detection, golden-path templates, Catalog UI).
- **Phase 20**: Complete (Production hardening: OpenAPI deduplication, HTTP security headers middleware, schema backup verification, low-concurrency benchmarks).

**Verified Totals:** `69` PostgreSQL tables | Alembic head `f9b07778a95a` | `169` OpenAPI paths | `49` backend tests passed | `36` frontend tests passed.

## Quick Start (Core Profile)

1. Copy `.env.example` to `.env` and configure secrets (plus `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` for live GitHub OAuth).
2. Start PostgreSQL 16 and Redis 7 (`core` profile):
   ```powershell
   docker compose --profile core up -d --wait
   ```
3. Run Alembic migrations & start the FastAPI backend:
   ```powershell
   cd backend
   ..\.venv\Scripts\alembic.exe -c alembic.ini upgrade head
   ..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
   ```
4. Start the React + Vite frontend:
   ```powershell
   cd frontend
   npm run dev
   ```
5. Run automated tests:
   ```powershell
   cd backend; ..\.venv\Scripts\pytest.exe -v
   cd frontend; npm test; npm run build
   ```
