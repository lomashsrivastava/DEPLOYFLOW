# DEPLOYFLOW — Master Gap Analysis (Stage 1)

**Date:** 2026-12-15  
**Baseline:** `v1.0.0-rc2` (`6ac1e89dfbcbe264bcb07769229f275c15a78f28`)

## 1. Gap Classification

| ID | Feature / Area | Severity | Current State | Remediation |
|---|---|---|---|---|
| GAP-01 | Production Dockerfiles (`backend/Dockerfile`, `frontend/Dockerfile`) | **P1** | Missing; only `docker-compose.yml` (`postgres`, `redis`, observability) exists | Create multi-stage non-root Dockerfiles with healthchecks |
| GAP-02 | Production Compose & Reverse Proxy (`docker-compose.prod.yml`, `infrastructure/nginx/nginx.conf`) | **P1** | Missing production API, worker, Beat, frontend, and Nginx reverse proxy stack | Create production Compose + Nginx reverse proxy + TLS/HTTPS config |
| GAP-03 | `GovernancePage.tsx` Interactive Controls | **P2** | Displays lists only; no UI form to create or evaluate a governance policy | Add interactive policy creation & evaluation form using `apiRequest` |
| GAP-04 | Real Public GitHub Repository Integration Test | **P1** | Only synthetic/mocked GitHub tests executed | Inspect & clone real public GitHub repo (read-only), execute real local CI stages (lint/test/build), and test webhook signature/idempotency |
| GAP-05 | External Credentials (`GITHUB_CLIENT_ID`, `GHCR_TOKEN`, Cloud/DNS/TLS) | **P2 (Blocker for Public Launch)** | Empty in `.env`; no GitHub remote or cloud hosting configured | Document exact blockers & commands; keep simulated fallbacks honestly labeled |
| GAP-06 | Legacy `PlaceholderPages.tsx` | **P3** | Unused Phase 1 placeholder component file | Leave harmlessly or verify `App.tsx` routes only real pages |
| GAP-07 | Live Browser QA Evidence | **P1** | Only Vitest/jsdom unit tests executed | Run real browser QA against live Uvicorn + Vite (`Stage 7`) |
