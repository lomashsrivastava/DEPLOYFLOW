# DEPLOYFLOW — Development Setup

All project dependencies, caches, and persistent volumes live inside `E:\Workplace\Active Projects\DEPLOYFLOW`:
- Python venv: `.venv/`
- Frontend packages: `frontend/node_modules/`
- Persistent DB/Redis data: `data/postgres/`, `data/redis/`

## Running Locally (`core` profile)
```powershell
docker compose --profile core up -d --wait
cd backend; ..\.venv\Scripts\alembic.exe -c alembic.ini upgrade head
..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
cd ..\frontend; npm run dev
```
