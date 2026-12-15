# DEPLOYFLOW — Technology Decisions

All technology choices prioritize stability, industry-standard DevOps adoption, strict containment within the project root (`E:\Workplace\Active Projects\DEPLOYFLOW`), and zero mandatory cloud spend for local development.

| Layer | Choice | Rationale | Alternatives Considered |
| :--- | :--- | :--- | :--- |
| **Frontend Framework** | React 18 + TypeScript + Vite | Fast HMR, strict typing, rich ecosystem for enterprise dashboards and data visualization. | Next.js (unnecessary SSR complexity for an internal/SaaS control plane) |
| **Styling & UI** | Tailwind CSS + Lucide Icons | Rapid, consistent design system with clean dark/light theme tokens and responsive layout. | Material UI (heavier bundle, harder to customize for DevOps dark mode) |
| **Backend API** | Python 3.12 + FastAPI + Pydantic v2 | Async-native, automatic OpenAPI docs, strong validation, ideal for DevOps/automation scripting. | Django (heavier ORM/template coupling), Go (slower iteration for Python-heavy tooling) |
| **ORM & Migrations** | SQLAlchemy 2.0 + Alembic | Mature relational modeling, explicit migrations, clean PostgreSQL support. | Tortoise ORM (less mature migration tooling) |
| **Primary Database** | PostgreSQL 16 (Dockerized, `./data/postgres`) | ACID compliance, JSONB for flexible pipeline/scan metadata, strong indexing. | SQLite (insufficient concurrency for API + Celery workers) |
| **Task Queue & Broker** | Celery + Redis 7 (Dockerized, `./data/redis`) | Proven distributed task execution, retries, scheduled health checks, clean Python integration. | RQ (fewer scheduling/canvas features), Temporal (overkill for initial scope) |
| **Auth & Security** | JWT (PyJWT) + Argon2/bcrypt (`passlib`) + Fernet encryption | Stateless API auth, strong password hashing, encrypted storage for GitHub OAuth tokens & env secrets. | Session cookies only (harder for API/CLI clients) |
| **Pipeline Execution** | GitHub Actions (primary) + Celery orchestration | Meets security requirement to avoid arbitrary remote shell execution in the API while delivering real CI/CD runs. | Custom Docker-in-Docker runner (higher security risk for initial release) |
| **Containerization** | Docker Engine + Docker Compose v5 | Local single-command startup with all data persisted in `./data/`. | Podman (less standard on Windows Docker Desktop) |
| **IaC & K8s** | Terraform + Helm + `kind` | Industry-standard IaC validation/planning and local Kubernetes cluster testing at \$0 cost. | Pulumi (smaller DevOps mindshare for portfolio), Minikube (heavier than `kind`) |
| **Observability** | Prometheus + Grafana + Loki + Grafana Alloy | Complete open-source metrics + centralized logs stack with secret redaction. | ELK Stack (much higher RAM footprint locally) |
| **DevSecOps** | Trivy + Gitleaks + Checkov + SonarQube | Covers container/FS CVEs, secret leaks, IaC misconfigurations, and SAST/quality gates. | Snyk (commercial SaaS dependency) |

## Project-Root Isolation Policy
- **Python**: Isolated virtual environment at `./.venv` (created via `python -m venv .venv`). No global `pip install`.
- **Node.js**: Dependencies installed strictly in `./frontend/node_modules`.
- **Databases & Observability**: All persistent data bind-mounted to `./data/{postgres,redis,prometheus,grafana,loki}`.
- **Local CLI Binaries**: Any downloaded CLIs (`terraform`, `helm`, `kind`) placed in `./.tools/bin` rather than system-wide directories.
