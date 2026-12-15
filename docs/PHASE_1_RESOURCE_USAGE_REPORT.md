# DEPLOYFLOW — Phase 1 Resource Usage Report

## 1. Docker Compose (`core` Profile Only)
Measured via `docker stats --no-stream`:

| Container | CPU % | Memory Usage / Limit | Mem % | Bind Mount |
| :--- | :--- | :--- | :--- | :--- |
| `deployflow-postgres` | `0.00%` | `48.72 MiB / 256 MiB` | `19.03%` | `./data/postgres` |
| `deployflow-redis` | `0.70%` | `7.94 MiB / 128 MiB` | `6.20%` | `./data/redis` |

## 2. Host RAM & Disk Space
- **Available RAM (with `core` containers running)**: **4.55 GB** free (out of 15.9 GB total).
- **`C:` Free Space**: **19.50 GB** (untouched by project data/caches).
- **`E:` Free Space**: **1,064.63 GB** (holds project root, `.venv`, `frontend/node_modules`, `.cache/`, `data/`, and Docker WSL2 storage at `E:\Workplace\Docker\DockerDesktopWSL`).
