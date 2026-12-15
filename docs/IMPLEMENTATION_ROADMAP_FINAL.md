# DEPLOYFLOW — Final Implementation Roadmap

## 1. Roadmap Critique & Adjustments

Reviewing the initial 11-phase plan identified three areas for improvement:
1. **Defer Heavy Infrastructure Until Core Works**: Trying to configure Kubernetes/Helm or SonarQube before the core API, auth, and pipeline state machine are solid slows down iteration and wastes RAM.
2. **Combine Overlapping Phases**:
   - *Environments + Deployments + Rollbacks* share the same release state machine (`deployments` → `releases` → `rollback_records`); designing their models together in Phase 1 (migrations) while implementing their features sequentially in Phases 5–6 avoids schema churn.
3. **Define a Clear MVP vs. Enterprise Extensions**:
   - **MVP (Phases 1–6)**: Delivers a complete, working, testable CI/CD & release platform with auth, RBAC, GitHub integration, real GitHub Actions pipelines, Docker image tracking, multi-environment deployments, health checks, and automatic rollback.
   - **Enterprise Extensions (Phases 7–11)**: Adds Terraform IaC, Kubernetes/Helm (`kind`), Prometheus/Grafana/Loki observability, DevSecOps scanners, notifications, and full audit documentation.

---

## 2. Finalized Phase Sequence

### Part A — Core MVP
- **Phase 1: Foundation, Database (23 tables), Auth, RBAC & Core UI**
  - Monorepo scaffold, `docker-compose.yml` (`core` profile), `.venv`, `frontend/node_modules`, Alembic migrations, Auth/RBAC/Orgs/Audit endpoints, UI shell + Login/Register/Dashboard/Orgs/Settings/Admin pages.
  - *Gate*: Backend pytest (auth, RBAC, tenant isolation) + Frontend Vitest pass.
- **Phase 2: GitHub OAuth, Repositories & Idempotent Webhooks**
  - GitHub OAuth (state + PKCE), encrypted token storage (`MultiFernet`), repo/branch/commit sync, HMAC-SHA256 webhook receiver with `webhook_deliveries` deduplication, `Repositories` UI.
  - *Gate*: Webhook HMAC + replay + OAuth state tests pass.
- **Phase 3: CI/CD Pipeline Builder & GitHub Actions Execution**
  - 11-stage pipeline model, `pipeline_stage_executions`, Celery workflow dispatch & status/log polling, `Pipeline Builder`, `Pipeline Executions`, `Pipeline Details` UI.
  - *Gate*: Pipeline state machine & config validation tests pass.
- **Phase 4: Docker Image Management & GHCR Integration**
  - Docker Buildx / Engine integration in worker, SHA tagging, immutable `sha256` digest tracking, GHCR metadata/publish, `Docker Images` UI.
  - *Gate*: Image build & digest verification tests pass.
- **Phase 5: Environments, Production Approval & Multi-Target Deployments**
  - `deployment_environments`, normalized `environment_secrets`, `deployment_approvals` (RBAC admin gate for production), Docker Compose / Linux / Helm deployment adapters, `Environments` & `Deployments` UI.
  - *Gate*: Production approval gate & local Compose deployment tests pass.
- **Phase 6: Health Checks, Release History & Automatic Rollback**
  - SSRF-safe health check worker, `releases` promotion, automatic rollback on failed post-deploy health check + manual rollback, `Rollbacks` UI.
  - *Gate*: Simulated health-check failure auto-rollback test passes.

### Part B — Enterprise & Observability Extensions
- **Phase 7: Terraform Infrastructure Management**
  - Isolated `terraform fmt`, `validate`, `plan`, and admin-approved `apply` (no auto-provision of paid AWS resources), `Infrastructure` UI.
- **Phase 8: Kubernetes & Helm (`kind` local cluster)**
  - Helm charts, K8s manifests (probes, HPA, limits, Ingress), `kind` local deployment verification, `Kubernetes` UI.
- **Phase 9: Observability (Prometheus, Grafana, Loki, Alloy)**
  - `observability` Compose profile, `/metrics`, provisioned Grafana dashboards, Loki + Alloy with secret redaction, `Monitoring` & `Logs` UI.
- **Phase 10: DevSecOps (Trivy, Gitleaks, Checkov, SonarQube) & Notifications**
  - `security` profile scanners, SBOM & scan result ingestion (no vulnerability suppression), Email/Slack notifications, `Security Reports` & `Notifications` UI.
- **Phase 11: End-to-End Testing, 15 Documentation Guides & Final Audit**
  - Full E2E suite, `TEST_REPORT.md`, `PROJECT_AUDIT.md`, and all 15 required markdown guides.
