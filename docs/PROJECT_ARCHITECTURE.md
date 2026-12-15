# DEPLOYFLOW — Project Architecture

## 1. Executive Summary

**DEPLOYFLOW** is an independent, enterprise-oriented CI/CD automation and deployment management platform. It enables engineering teams to connect GitHub repositories, configure multi-stage CI/CD pipelines, execute real builds via GitHub Actions and isolated workers, build and scan container images, manage multi-environment releases (Development, Testing, Staging, Production) with approval gates, orchestrate deployments across Docker Compose, Linux hosts, and Kubernetes (Helm / `kind`), monitor system health via Prometheus/Grafana/Loki, and perform automated or manual rollbacks.

All source code, runtime dependencies (`.venv`, `node_modules`), local tool caches, and persistent service data volumes (PostgreSQL, Redis, Prometheus, Grafana, Loki) are strictly contained within the selected project root (`E:\Workplace\Active Projects\DEPLOYFLOW`).

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    User["User / DevOps Engineer (Browser)"] --> Frontend["Frontend: React + TypeScript + Vite + Tailwind CSS"]
    Frontend -->|HTTPS / REST + WebSocket| API["Backend API: FastAPI + Pydantic + SQLAlchemy"]
    GitHub["GitHub (OAuth, Webhooks, Actions, GHCR)"] -->|Signed Webhooks| API
    API <-->|GitHub REST / GraphQL API| GitHub

    API --> Postgres[("PostgreSQL (Local Data Volume)")]
    API --> Redis[("Redis (Broker & Cache)")]
    Redis --> Worker["Celery Worker (Async Orchestration)"]
    Worker --> Postgres
    Worker --> GitHub
    Worker --> Docker["Docker Engine / Buildx"]
    Worker --> K8s["Kubernetes / Helm / kind"]
    Worker --> TF["Terraform CLI (Plan / Validate)"]
    Worker --> Sec["DevSecOps Scanners (Trivy, Gitleaks, Checkov, SonarQube)"]

    subgraph Observability Stack
        Prom["Prometheus"] --> Grafana["Grafana Dashboards"]
        Alloy["Grafana Alloy"] --> Loki["Loki Centralized Logs"]
        Loki --> Grafana
        API -->|/metrics| Prom
        Worker -->|logs| Alloy
    end
```

---

## 3. Monorepo Structure

```text
DEPLOYFLOW/
├── frontend/                   # React + TypeScript + Vite + Tailwind CSS (20 pages)
├── backend/                    # FastAPI application, SQLAlchemy models, Alembic migrations, API routes
├── worker/                     # Celery tasks: pipeline sync, Docker build, health checks, rollback, scans
├── infrastructure/
│   ├── terraform/              # Reusable Terraform modules & environment configs (AWS / local)
│   ├── kubernetes/             # K8s manifests, namespaces, ingress, HPA, probes
│   └── helm/                   # Helm charts for DEPLOYFLOW & sample target workloads
├── integrations/
│   ├── github/                 # GitHub OAuth, HMAC webhook verification, Actions dispatch & polling
│   ├── docker/                 # Docker Engine API wrapper & Buildx helpers
│   └── registry/               # GHCR / OCI registry digest & metadata client
├── monitoring/
│   ├── prometheus/             # prometheus.yml & alert rules
│   ├── grafana/                # Provisioned datasources & dashboards
│   └── loki/                   # Loki & Grafana Alloy configs
├── security/                   # Gitleaks, Trivy, Checkov, SonarQube configs & policies
├── scripts/                    # Bootstrap, local setup, seed, and verification scripts
├── tests/                      # End-to-end & cross-service integration tests
├── docs/                       # Architecture, plans, guides, and audit reports
├── data/                       # All local persistent volumes (postgres, redis, prometheus, grafana, loki)
├── .github/workflows/          # Self-hosting CI/CD workflows for DEPLOYFLOW
├── docker-compose.yml          # Primary local orchestration entry point
├── .env.example                # Documented environment variable template
└── README.md
```

---

## 4. Core Architectural Layers

1. **Presentation Layer (`frontend/`)**:
   - Single-page application built with React, TypeScript, Vite, and Tailwind CSS.
   - Dark/light theme support, responsive sidebar, role-aware navigation, real-time status polling/streaming, and 20 functional pages covering Auth, Organizations, Repositories, Pipeline Builder/Executions/Details, Docker Images, Environments, Deployments, Rollbacks, Infrastructure, Kubernetes, Monitoring, Logs, Security Reports, Notifications, Settings, and Administration.
2. **Control Plane API (`backend/`)**:
   - Stateless FastAPI service handling JWT authentication, RBAC (`admin`, `developer`), organization scoping, encrypted secret/token storage (Fernet/AES-GCM), webhook signature validation, and REST endpoints for all 14 modules (A–N).
   - Never executes untrusted shell commands directly in the API process; delegates asynchronous or external operations to Celery workers or GitHub Actions.
3. **Execution & Automation Plane (`worker/`)**:
   - Celery workers backed by Redis for asynchronous jobs: dispatching & polling GitHub Actions workflows, verifying container image digests, running post-deployment HTTP/TCP health checks, triggering automatic rollbacks on failure, executing `terraform validate/plan` in isolated workspaces, running security scanners, and dispatching Slack/Email notifications.
4. **Persistence Layer (`data/` + PostgreSQL + Redis)**:
   - PostgreSQL stores all relational entities (18 core tables) with Alembic schema migrations.
   - Redis serves as Celery message broker, result backend, and short-lived cache.
   - All bind-mounted volumes reside under `./data/` inside the project root.
5. **Observability & Security Plane (`monitoring/`, `security/`)**:
   - Prometheus scrapes FastAPI `/metrics` and container/node metrics.
   - Grafana Alloy ships structured application, pipeline, deployment, and security logs to Loki (with secret redaction filters).
   - Grafana visualizes metrics and logs in pre-provisioned dashboards.
   - Trivy, Gitleaks, Checkov, and SonarQube provide secret detection, dependency/image vulnerability scanning, IaC security checks, and code quality gates.

---

## 5. Feasibility Audit (Current Environment)

### Verified Available Tools on Host
- **Python**: `3.12.10` (installed)
- **Node.js / npm**: `v24.13.0` (installed)
- **Docker / Docker Compose**: `Docker 29.6.1`, `Compose v5.2.0` (installed)
- **Git**: installed
- **kubectl**: installed

### Tools Managed via Project-Local Containers / Installs
- **PostgreSQL, Redis, Prometheus, Grafana, Loki, Grafana Alloy**: Run as Docker Compose services with bind mounts under `./data/`.
- **Trivy, Gitleaks, Checkov, SonarQube**: Run as containerized scanners or project-local tools (`.venv` for Checkov/Python tools; Docker images for Trivy/Gitleaks/SonarQube).
- **Terraform, Helm, kind**: Optional local binaries (can be installed into `./.tools/bin` inside the project root or executed via official Docker images without modifying global system state).

### Key Feasibility Constraints & Mitigations
- **Real GitHub Integration**: Requires a user-created GitHub OAuth App and a test repository with a webhook tunnel (e.g., `ngrok` / `cloudflared` or local polling fallback) for live webhook delivery.
- **Zero Paid Cloud Requirement**: All local development, Kubernetes (`kind`), registry testing, Terraform validation/planning, and observability run 100% locally at \$0 cost. AWS provisioning is gated behind explicit approval and disabled by default.
