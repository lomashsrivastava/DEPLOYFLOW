# DEPLOYFLOW

**Enterprise CI/CD Automation, GitOps, DevSecOps & Internal Developer Platform (Phases 1–20)**

All source code, virtual environments (`.venv/`), Node dependencies (`frontend/node_modules/`), local caches (`.cache/`), backups (`backups/`), and persistent data volumes (`data/`) are contained inside `E:\Workplace\Active Projects\DEPLOYFLOW`.

## 1. Architecture & Technology Stack
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic (`f9b07778a95a`), Celery + Redis 7.
- **Database:** PostgreSQL 16 (`70` tables in `public`: `alembic_version` + `69` application tables) with composite tenant foreign keys `(id, organization_id)`.
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide icons.
- **Details:** See [ARCHITECTURE.md](docs/ARCHITECTURE.md) and [SECURITY_MODEL.md](docs/SECURITY_MODEL.md).

## 2. Phase 1–20 Feature Matrix

| Phases | Scope | Status |
|---|---|---|
| 1–2 | Auth (Argon2id, JWT rotation), 4-tier RBAC, composite tenant FKs, GitHub OAuth PKCE & HMAC webhooks | Complete |
| 3–4 | Safe YAML CI pipeline builder, GitHub Actions workflow gen, Docker Buildx, `sha-<40>` tags, GHCR & SBOM | Complete (CLI/GHCR simulated when unconfigured) |
| 5–6 | Environments, `MultiFernet` secrets, approvals, multi-target deployments, releases & rollbacks | Complete (`mock_sandbox` adapter) |
| 7–8 | Terraform workspaces/plans/drift, Kubernetes cluster registration, manifest validation & Helm | Complete (Simulated external CLIs) |
| 9–10 | Prometheus metrics, correlation/trace headers, alerts/SLOs, DevSecOps scans & blocking gates | Complete (Simulated scanners) |
| 11–15 | Readiness report, GitOps drift/reconcile, progressive canary/blue-green, SLSA provenance, PR previews + Celery Beat TTL | Complete (Simulated adapters) |
| 16–20 | Governance enforcement + Redis OIDC/JWKS, DORA & FinOps, deterministic AI, Service Catalog/IDP, security headers & full backup/restore | Complete (Documented limitations) |

## 3. Installation, Docker, Netlify & Render Deployment
- **GitHub Repository:** `https://github.com/lomashsrivastava/DEPLOYFLOW` (branch `release/v1.0.0`)
- **Docker Compose (`core` / `prod`):** See [DOCKER_SETUP_GUIDE.md](DOCKER_SETUP_GUIDE.md) and [DOCKER_ARCHITECTURE.md](DOCKER_ARCHITECTURE.md).
- **Netlify (Frontend):** See [NETLIFY_DEPLOYMENT_CONFIGURATION.md](NETLIFY_DEPLOYMENT_CONFIGURATION.md) (`netlify.toml` configured for `frontend/` → `dist/` with SPA redirect).
- **Render (Backend, PG, Redis, Celery):** See [RENDER_DEPLOYMENT_CONFIGURATION.md](RENDER_DEPLOYMENT_CONFIGURATION.md) and [PRODUCTION_ENVIRONMENT_VARIABLES_TEMPLATE.md](PRODUCTION_ENVIRONMENT_VARIABLES_TEMPLATE.md).
- **Local Development:** See [INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md):
```powershell
docker compose --profile core up -d --wait
cd backend; ..\.venv\Scripts\alembic.exe -c alembic.ini upgrade head
..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
cd frontend; npm run dev
```

## 4. End-to-End Demonstration & Screenshots
Run the 17-step synthetic demonstration:
```powershell
cd backend; ..\.venv\Scripts\python.exe ..\scripts\run_portfolio_demo.py
```
See [DEMO_GUIDE.md](docs/DEMO_GUIDE.md) and [DEMO_WALKTHROUGH.md](docs/DEMO_WALKTHROUGH.md) for browser screenshot instructions across `/`, `/pipelines`, `/images`, `/deployments`, `/gitops`, `/governance`, `/analytics`, `/ai-intelligence`, and `/catalog`.

## 5. Testing
```powershell
cd backend; ..\.venv\Scripts\pytest.exe -v
cd frontend; npm test -- --run; npx tsc --noEmit; npm run build
```

## 6. Security Features
Argon2id hashing, JWT refresh-token rotation & reuse detection, `MultiFernet` encryption at rest, composite PostgreSQL tenant FKs, SSRF & path-traversal validation, HTTP security headers (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`, `CSP`), Redis-backed OIDC PKCE + JWKS verification, and execution-boundary governance gates. See [SECURITY_MODEL.md](docs/SECURITY_MODEL.md).

## 7. Real vs. Simulated Integrations & Known Limitations
- **Real:** PostgreSQL 16, Redis 7, Auth/RBAC/Audit, full `pg_dump`/`pg_restore` backup, DORA/FinOps DB analytics, deterministic AI failure/risk engine, `PyJWT` JWKS verification (test fixtures).
- **Simulated / Unavailable:** `trivy`, `gitleaks`, `semgrep`, `checkov`, `cosign`, `syft`, `terraform`, `helm`, `opa`, live K8s/ingress, external Vault/OIDC IdP, external LLMs, and optional Celery Beat worker in `core` profile.
- See [INTEGRATION_CAPABILITIES.md](docs/INTEGRATION_CAPABILITIES.md) and [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## 8. Backup & Recovery
Full PostgreSQL custom backups (`pg_dump -Fc`) are stored in `backups/` (excluded from Git) with SHA-256 verification and isolated restore testing via `app/services/backup_service.py`. See [PHASE_20_BACKUP_RESTORE_REPORT.md](docs/PHASE_20_BACKUP_RESTORE_REPORT.md).
