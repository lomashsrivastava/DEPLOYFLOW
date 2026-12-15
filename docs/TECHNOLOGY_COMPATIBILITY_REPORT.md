# DEPLOYFLOW — Technology Compatibility Report

**Audit Date:** 2026-12-14  
**Host OS:** Windows  
**Project Root:** `E:\Workplace\Active Projects\DEPLOYFLOW`

---

## 1. Host Tool Verification (VERIFIED)

| Tool | Status | Exact Verified Version / Path | Notes |
| :--- | :--- | :--- | :--- |
| **Python** | VERIFIED | `Python 3.12.10` (`C:\Users\Dell\AppData\Local\Programs\Python\Python312\python.exe`) | Compatible with FastAPI, SQLAlchemy 2.0, Pydantic v2, Celery 5.4+. |
| **Node.js** | VERIFIED | `v24.13.0` (`C:\Program Files\nodejs\node.exe`) | Current LTS/modern release; compatible with Vite 5/6 and React 18/19. |
| **npm** | VERIFIED | `11.6.2` (`C:\Program Files\nodejs\npm.ps1`) | Compatible with `package-lock.json` v3. |
| **Docker CLI** | VERIFIED | `29.6.1` (build `8900f1d`) | Daemon currently **STOPPED** (`dockerDesktopLinuxEngine` pipe unavailable). |
| **Docker Compose** | VERIFIED | `v5.2.0` | Supports `profiles`, `depends_on` health conditions, and bind mounts. |
| **Git** | VERIFIED | `2.50.1.windows.1` | Installed and ready. |
| **kubectl** | VERIFIED | `Client Version: v1.36.1`, `Kustomize Version: v5.8.1` | Ready for Phase 8 (`kind`). |
| **psql / redis-server** | NOT INSTALLED | — | Will run inside Docker Compose containers (no host install needed). |
| **terraform / helm / kind** | NOT INSTALLED | — | Recommended: run via pinned Docker images or install binaries into `./.tools/bin/`. |
| **trivy / gitleaks / checkov** | NOT INSTALLED | — | Recommended: Trivy/Gitleaks via official Docker images; Checkov inside `./.venv` or Docker. |

---

## 2. Planned Stack Compatibility Matrix

| Component | Recommended Pinned Version | Python 3.12 / Node 24 Compatibility | Cross-Dependency Notes |
| :--- | :--- | :--- | :--- |
| **FastAPI** | `0.115.x` | Full Python 3.12 support | Pairs natively with `pydantic>=2.9,<2.12` and `uvicorn[standard]>=0.32`. |
| **SQLAlchemy** | `2.0.36+` | Full Python 3.12 support | Use `psycopg[binary]>=3.2` (sync/async) or `asyncpg` + `psycopg2-binary`. |
| **Alembic** | `1.14.x` | Full Python 3.12 support | Compatible with SQLAlchemy 2.0 declarative models. |
| **PostgreSQL** | `16-alpine` (Docker) | N/A (Container) | Lightweight image (~90 MB compressed), stable for JSONB and partial indexes. |
| **Redis** | `7-alpine` (Docker) | N/A (Container) | Lightweight (~15 MB compressed), fully supported by Celery 5.4+. |
| **Celery** | `5.4.x` | Full Python 3.12 support | Use `celery[redis]==5.4.x`. **Windows Note**: On Windows host, Celery requires `--pool=solo` for local debugging, OR run Celery inside Linux Docker container (recommended). |
| **React** | `18.3.x` (or `19.x`) | Full Node 24 support | **Recommend React 18.3.x** for widest compatibility with chart/UI libraries (Recharts/Lucide/Testing Library). |
| **Vite** | `6.x` | Full Node 24 support | Fast HMR, TypeScript 5.6+ support. |
| **Tailwind CSS** | `3.4.x` (or `4.x`) | Full Node 24 support | **Recommend Tailwind 3.4.x** for predictable `tailwind.config.ts` dark-mode class toggling and plugin stability, or v4 with `@tailwindcss/vite`. |

---

## 3. Compatibility Risks Identified
1. **Celery on Windows Host**: Celery does not support `prefork` on Windows. Running the Celery worker inside a Linux Docker container (`python:3.12-slim`) avoids Windows multiprocessing issues completely.
2. **Line Endings (CRLF vs LF)**: Shell scripts in `scripts/` and `.github/` must enforce LF via `.gitattributes` so Linux containers execute them without `\r` errors.
