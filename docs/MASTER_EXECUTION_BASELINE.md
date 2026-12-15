# DEPLOYFLOW — Master Execution Baseline (Stage 0)

**Date:** 2026-12-15  
**Project Root:** `E:\Workplace\Active Projects\DEPLOYFLOW`  
**Active Branch:** `release/v1.0.0` (branched from `master` at `6ac1e89dfbcbe264bcb07769229f275c15a78f28`)

## 1. Preserved Tags & References
- `v1.0.0-rc1`: `b275c0ba4a755ed5a7b109acb5f43aa6507f847a` (annotated)
- `v1.0.0-rc2`: `6ac1e89dfbcbe264bcb07769229f275c15a78f28` (annotated, verified)
- `git remote -v`: None configured
- Untracked at Stage 0 start: `docs/RC2_RELEASE_VERIFICATION_REPORT.md`

## 2. Environment & Services
- **Python:** `3.12.10` (`.venv/`)
- **Node.js:** `v24.13.0` (`frontend/node_modules/`)
- **Docker `core` Profile:** `deployflow-postgres` (PG 16, healthy) + `deployflow-redis` (Redis 7, healthy)
- **Alembic Head:** `f9b07778a95a` (`70` tables in `public`)
- **Verified RC2 Test Baseline:** `53` backend tests passed, `19` frontend files / `36` tests passed, `tsc --noEmit` & `vite build` passed.
- **External Credentials:** No `GITHUB_CLIENT_ID`/`GITHUB_CLIENT_SECRET`, `GHCR_TOKEN`, cloud hosting, or domain/TLS credentials configured in `.env`.
