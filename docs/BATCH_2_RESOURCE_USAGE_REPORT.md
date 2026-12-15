# DEPLOYFLOW — Batch 2 Resource Usage Report

- **Docker Compose Profile**: `core` only (`deployflow-postgres`, `deployflow-redis`).
- **Measured Container Usage** (`docker stats --no-stream`):
  - `deployflow-postgres`: `66 MiB / 256 MiB` (`3.15%` CPU)
  - `deployflow-redis`: `9.328 MiB / 128 MiB` (`1.26%` CPU)
- **Host Available RAM**: `4.34 GB` free on 16 GB Windows 10 host.
- **Resource Discipline**: No local Kubernetes cluster or heavy optional stacks started.
