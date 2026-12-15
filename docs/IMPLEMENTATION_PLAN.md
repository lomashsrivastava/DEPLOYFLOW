# DEPLOYFLOW — Implementation Plan

> [!NOTE]
> **Superseded by**: [IMPLEMENTATION_ROADMAP_FINAL.md](file:///e:/Workplace/Active%20Projects/DEPLOYFLOW/docs/IMPLEMENTATION_ROADMAP_FINAL.md) and [HARDWARE_AND_RESOURCE_PLAN.md](file:///e:/Workplace/Active%20Projects/DEPLOYFLOW/docs/HARDWARE_AND_RESOURCE_PLAN.md).  
> **Historical Note**: This initial plan referenced 18 tables and an unprofiled Compose stack. The finalized roadmap uses the **23-table schema**, splits execution into **MVP (Phases 1–6)** and **Enterprise Extensions (Phases 7–11)**, and enforces **5 Docker Compose profiles** (`core`, `observability`, `security`, `sonarqube`, `k8s`).

All development is strictly phased, tested per module before advancing, and contained within `E:\Workplace\Active Projects\DEPLOYFLOW` (including `.venv`, `frontend/node_modules`, and `./data/*` volumes).

---

## Phase 1: Project Architecture, Database, Auth & Core Dashboard
- Initialize monorepo layout (`frontend/`, `backend/`, `worker/`, `infrastructure/`, `integrations/`, `monitoring/`, `security/`, `scripts/`, `tests/`, `docs/`, `data/`).
- Create `.env.example`, `docker-compose.yml` (PostgreSQL 16, Redis 7, Backend, Worker, Frontend), and local `./.venv` + `./frontend/node_modules`.
- Implement SQLAlchemy 2.0 models (all 18 core tables) and initial Alembic migration.
- Implement Module A: Registration, Login, JWT access/refresh, Argon2 password hashing, RBAC (`admin`, `developer`), Organizations & Members, Audit logging.
- Build Frontend shell (dark/light theme, responsive sidebar, auth flow, Login, Registration, Main Dashboard, Organizations, User Settings, Administration) with full API integration.
- **Verification**: Pytest unit & auth/RBAC integration tests + Vitest frontend component tests.

## Phase 2: GitHub OAuth, Repository Integration & Webhooks
- Implement Module B: GitHub OAuth 2.0 callback & encrypted token storage, repository listing/sync, branch & commit history endpoints.
- Implement HMAC-SHA256 webhook receiver for `push` and `pull_request` events.
- Build `Repositories` UI page with OAuth connect, repo/branch selector, webhook status, and commit history.
- **Verification**: Webhook signature tests (valid/invalid/replay) & mocked/live GitHub API tests.

## Phase 3: CI/CD Pipeline Configuration & GitHub Actions Execution
- Implement Module C & D: Pipeline CRUD, 11-stage pipeline model, GitHub Actions workflow dispatch & status/log polling via Celery.
- Build `Pipeline Builder`, `Pipeline Executions`, and `Pipeline Details` pages (stage graph, job logs, duration, retry).
- **Verification**: Pipeline config validation tests, stage state machine tests, and real GitHub Actions dispatch test (when credentials provided).

## Phase 4: Docker Builds, Image Tagging & GHCR Integration
- Implement Module E: Docker Engine API / Buildx integration, SHA-tagged image builds, digest tracking, GHCR metadata & publishing, SBOM attachment.
- Build `Docker Images` UI page with digest promotion guardrails.
- **Verification**: Docker build & digest verification integration tests.

## Phase 5: Environments & Deployment Management
- Implement Module F & G: `development`, `testing`, `staging`, `production` environments with encrypted per-env secrets, URLs, and production approval gates.
- Support Docker Compose, Linux host (SSH/local), Kubernetes, and Helm deployment targets.
- Build `Environments` and `Deployments` UI pages.
- **Verification**: Production approval RBAC tests & local Docker Compose deployment test.

## Phase 6: Health Checks, Release History & Automatic Rollback
- Implement Module H: Post-deployment health check Celery task, release history tracking, automatic rollback to previous known-good image digest on failure, and manual rollback trigger (never auto-reversing destructive DB migrations).
- Build `Rollbacks` UI page.
- **Verification**: Simulated health-check failure triggering automatic rollback + manual rollback tests.

## Phase 7: Infrastructure Management (Terraform & AWS)
- Implement Module I: Terraform configurations (`infrastructure/terraform/`), `fmt`, `validate`, `plan` execution in isolated workspaces, and explicit approval gate before `apply`. Zero automatic provisioning of paid AWS resources.
- Build `Infrastructure` UI page.
- **Verification**: `terraform fmt`/`validate` tests against local/mocked configs.

## Phase 8: Kubernetes & Helm Integration
- Implement Module J: Kubernetes manifests & Helm charts (`infrastructure/helm/`, `infrastructure/kubernetes/`) with namespaces, ConfigMaps, Secrets, Ingress, readiness/liveness probes, resource limits, HPA, rolling updates, and `kind` local cluster support.
- Build `Kubernetes` UI page.
- **Verification**: Helm lint/template tests and `kubectl`/`kind` deployment verification.

## Phase 9: Observability (Prometheus, Grafana, Loki, Alloy)
- Implement Module K & L: FastAPI `/metrics`, Prometheus scrape config, pre-built Grafana dashboards, Loki + Grafana Alloy log collection with secret redaction.
- Build `Monitoring` and `Logs` UI pages (integrating metrics & searchable logs).
- **Verification**: Metrics endpoint & log ingestion/redaction tests.

## Phase 10: DevSecOps & Notifications
- Implement Module M & N: Gitleaks, Trivy, Checkov, SonarQube integration and `Security Reports` UI; Email (SMTP) & Slack webhook notifications and `Notifications` UI.
- **Verification**: Scanner output parsing tests (verifying critical vulns are not suppressed) and notification dispatch tests.

## Phase 11: End-to-End Testing, Documentation & Final Audit
- Complete all 15 required markdown guides in `docs/` and root `README.md`.
- Run full test suite and generate `TEST_REPORT.md` and `PROJECT_AUDIT.md` separating completed, partially completed, and blocked items.
