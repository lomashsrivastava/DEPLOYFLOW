# DEPLOYFLOW — Stage 1 Live Chrome Manual QA Report

**Date:** 2026-12-15  
**Browser:** Live Chrome (`127.0.0.1:9222` remote debugging)  
**Application URL:** `http://127.0.0.1:5180/` (API proxied to `http://127.0.0.1:8010`)  
**Status:** **`PASS`** (0 network 500s across 101 requests; 0 uncaught UI exceptions)

## 1. Authentication & Dashboard
- **`/api/v1/health`:** PASS (`{"status":"ok","service":"deployflow-api"}`)
- **Invalid Login (`/login`):** PASS (`401`, displayed `"Invalid email or password."`)
- **Registration (`/register`):** PASS (`qa.live.4921@example.com`, `201` + `200` login, redirected to `/`)
- **Dashboard (`/`):** PASS (workspace `"QA Live's Workspace"`, metrics cards, Recent Organization Activity)
- **Logout & Route Protection:** PASS (`Sign out` → `POST /api/v1/auth/logout` `204` → `/login`; navigating to `/` redirects to `/login`)

## 2. Route-by-Route Verification
- **`/organizations`:** PASS
- **`/repositories`:** PASS
- **`/pipelines`:** PASS
- **`/images`:** PASS (`GHCR_TOKEN not configured; local mock verification mode.`)
- **`/environments`:** PASS (created `qa-env`, `201`)
- **`/deployments`:** PASS
- **`/releases`:** PASS
- **`/gitops`:** PASS
- **`/progressive`:** PASS
- **`/governance`:** PASS (created `qa-gov-pol` in `block` mode, `201`, rendered under `Policies (1)`)
- **`/analytics`:** PASS (DORA shows `Unavailable`; FinOps shows `No billing/sample data`)
- **`/ai-intelligence`:** PASS (submitted `ModuleNotFoundError: foo`, `201`, rendered `deterministic_fallback` `82%`)
- **`/catalog`:** PASS (registered `qa-svc`, `201`, rendered alongside 3 Golden-Path Templates)
- **`/audit-logs`:** PASS (rendered `catalog.service.created`, `ai.pipeline_failure.analyzed`, `governance.policy.created`, `environment.created`)
- **`/settings`:** PASS

## 3. Console & Network Diagnostics
- **Network 500s:** `0` (`101` captured requests, only expected `401` on invalid login test).
- **Non-blocking dev warnings:** React Router v7 future flag warnings, dev HMR WebSocket message, and browser extension `unload` permissions-policy notice.
