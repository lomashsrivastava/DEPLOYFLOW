# DEPLOYFLOW — Phase 10 Resource Usage Report

- **Docker Compose Profile**: `core` only (`deployflow-postgres`, `deployflow-redis`).
- **Measured Container Usage** (`docker stats --no-stream`):
  - `deployflow-postgres`: `63.98 MiB / 256 MiB` (`7.11%` CPU)
  - `deployflow-redis`: `8.941 MiB / 128 MiB` (`13.07%` CPU)
- **Host Available RAM**: `4.35 GB` free on 16 GB Windows 10 host.
- **Scanner Concurrency**: Bounded to 1 concurrent scan via `_SCAN_SEMAPHORE = threading.Semaphore(1)`.
