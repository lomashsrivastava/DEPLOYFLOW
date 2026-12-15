# DEPLOYFLOW — Phase 2 Resource Usage Report

## 1. Docker Compose (`core` Profile Only)
Measured via `docker stats --no-stream`:

| Container | CPU % | Memory Usage / Limit | Mem % | Bind Mount |
| :--- | :--- | :--- | :--- | :--- |
| `deployflow-postgres` | `0.00%` | `50.05 MiB / 256 MiB` | `19.55%` | `./data/postgres` |
| `deployflow-redis` | `0.67%` | `8.01 MiB / 128 MiB` | `6.26%` | `./data/redis` |

## 2. Host RAM
- **Available RAM**: **4.28 GB** free out of **15.9 GB** total.
- No optional profiles (`observability`, `security`, `sonarqube`, `k8s`) were started.
