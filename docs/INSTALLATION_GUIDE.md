# DEPLOYFLOW — Installation & Reproducible Startup Guide

**Project Root:** `E:\Workplace\Active Projects\DEPLOYFLOW`  
**Default Profile:** Docker Compose `core` (PostgreSQL 16 + Redis 7)

## 1. Prerequisites
- Windows 10/11 (or Linux/macOS) with Docker Desktop (Linux engine)
- Python 3.12 (`.venv/` in project root)
- Node.js 24 (`frontend/node_modules/` in project root)

## 2. Reproducible Startup Procedure

1. **Configure Environment:**
   Copy `.env.example` to `.env` and set `JWT_SECRET_KEY` and `ENCRYPTION_KEYS` (never commit `.env`).
2. **Start Core Infrastructure (`core` profile only):**
   ```powershell
   docker compose --profile core up -d --wait
   ```
3. **Verify PostgreSQL & Redis Health:**
   ```powershell
   docker ps --format "table {{.Names}}\t{{.Status}}"
   docker exec deployflow-postgres pg_isready -U deployflow -d deployflow
   docker exec deployflow-redis redis-cli ping
   ```
4. **Apply Database Migrations:**
   ```powershell
   cd backend
   ..\.venv\Scripts\alembic.exe -c alembic.ini upgrade head
   ..\.venv\Scripts\alembic.exe -c alembic.ini current
   ```
   Expected head: `f9b07778a95a (head)`.
5. **Start FastAPI Backend:**
   ```powershell
   cd backend
   ..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
   ```
   OpenAPI docs: `http://127.0.0.1:8000/api/v1/docs`
6. **Start React + Vite Frontend:**
   ```powershell
   cd frontend
   npm run dev
   ```
   UI URL: `http://127.0.0.1:5173`
7. **Create a Demo Organization:**
   Register a user via `POST /api/v1/auth/register` (automatically provisions a personal organization) or via the `/register` UI page.

## 3. Running Automated Test Suites
```powershell
cd backend; ..\.venv\Scripts\pytest.exe -v
cd frontend; npm test -- --run; npx tsc --noEmit; npm run build
```

## 4. Safe Shutdown
Stop Uvicorn and Vite (`Ctrl+C`), then stop containers without deleting volumes:
```powershell
docker compose --profile core down
```
*(Never pass `-v` unless you intend to destroy local database volumes.)*
