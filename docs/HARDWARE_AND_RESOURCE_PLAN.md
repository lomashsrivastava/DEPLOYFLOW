# DEPLOYFLOW — Hardware, Resource & Storage Isolation Plan

**Audit Date:** 2026-12-14  
**Project Root:** `E:\Workplace\Active Projects\DEPLOYFLOW`

---

## 1. Verified Host Hardware & Disk Capacity

| Resource | Measured Value | Assessment |
| :--- | :--- | :--- |
| **CPU** | Intel Core i7-8550U @ 1.80GHz (4 Cores / 8 Logical) | Adequate for core stack + 1 optional profile at a time. |
| **Total RAM** | **15.9 GB** | Tight for running full observability + SonarQube + Kubernetes simultaneously. |
| **Free RAM (at audit)** | **5.56 GB** | **Critical**: Requires lightweight Compose profiles and memory limits (`mem_limit`). |
| **Drive `C:\`** | **19.94 GB Free** (98.66 GB Used) | **CRITICAL RISK**: Default Docker WSL2 VHDX and caches live on `C:\`. |
| **Drive `E:\`** | **1,066.47 GB Free** (796.54 GB Used) | Ample space for all project code, `.venv`, `node_modules`, `./data/*`, and Docker images. |

---

## 2. Docker Compose Profile Strategy (RAM Management)

To keep memory usage under ~3–4 GB during normal development, services MUST be separated into Compose profiles:

| Profile | Services | Est. RAM | When to Run |
| :--- | :--- | :--- | :--- |
| **`core`** (Default) | `postgres` (256M), `redis` (128M), `backend` (384M), `worker` (384M), `frontend` (384M) | **~1.5 GB** | Always during development (Phases 1–6). |
| **`observability`** | `prometheus` (256M), `loki` (256M), `alloy` (128M), `grafana` (256M) | **~0.9 GB** | When testing Phase 9 dashboards/logs. |
| **`security`** | `trivy`, `gitleaks`, `checkov` (ephemeral CLI runs) | **~0.3 GB peak** | Run on-demand as one-shot containers. |
| **`sonarqube`** | `sonarqube` (2G) + `sonar-db` | **~2.5 GB** | **Optional / On-demand only** (stop `observability` or `k8s` first). |
| **`k8s`** | `kind` single-node cluster | **~2.0–3.0 GB** | Phase 8 Kubernetes/Helm testing only. |

**Rule**: Never run `observability` + `sonarqube` + `k8s` simultaneously on a 15.9 GB host.

---

## 3. Storage Isolation & Exceptions Audit

### Contained Strictly Inside `E:\Workplace\Active Projects\DEPLOYFLOW`
- **Python Virtualenv**: `E:\Workplace\Active Projects\DEPLOYFLOW\.venv`
- **Node Dependencies**: `E:\Workplace\Active Projects\DEPLOYFLOW\frontend\node_modules`
- **Package Caches** (via `.env` / wrapper scripts):
  - `PIP_CACHE_DIR=E:\Workplace\Active Projects\DEPLOYFLOW\.cache\pip`
  - `npm_config_cache=E:\Workplace\Active Projects\DEPLOYFLOW\.cache\npm`
- **Local Tool Binaries** (Phase 7/8): `E:\Workplace\Active Projects\DEPLOYFLOW\.tools\bin`
- **Persistent Service Data Bind Mounts**:
  - `./data/postgres` → `/var/lib/postgresql/data`
  - `./data/redis` → `/data`
  - `./data/prometheus` → `/prometheus`
  - `./data/grafana` → `/var/lib/grafana`
  - `./data/loki` → `/loki`

### Known Exceptions Outside Project Root (Host/Docker Desktop Level)
1. **Docker Desktop WSL2 Virtual Disk (`ext4.vhdx` / `docker_data.vhdx`)**:
   - Docker Desktop manages container images and build cache in a single WSL2 VHDX, which defaults to `C:\Users\Dell\AppData\Local\Docker\wsl\`.
   - **Mandatory Pre-Phase-1 Action**: In Docker Desktop **Settings → Resources → Advanced → Disk image location**, change the path from `C:\Users\Dell\AppData\Local\Docker\wsl` to `E:\DockerData` (or `E:\Workplace\Active Projects\DEPLOYFLOW\.docker-data`). With only 19.94 GB free on `C:\`, pulling all project images to `C:\` will cause disk exhaustion.
2. **Windows WSL2 Swap / System Temp**: Managed by Windows/WSL2 (`%USERPROFILE%\.wslconfig` can cap WSL2 memory at `6GB` if needed).
