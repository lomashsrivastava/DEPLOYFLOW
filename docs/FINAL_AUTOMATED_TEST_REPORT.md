# DEPLOYFLOW — Stage 5 Final Automated Test Report

**Date:** 2026-12-15  
**Branch:** `release/v1.0.0`

## 1. Backend & Database Verification
- **Backend `pytest -v`:** **`54 passed`**, `1` warning (`60.52s`)
- **Alembic:** `f9b07778a95a (head)` (`70` PostgreSQL tables in `public`)
- **OpenAPI:** `169` paths, zero duplicate Operation ID warnings

## 2. Controlled API Latency Measurements (Local Host)
- `POST /api/v1/auth/login`: `259.29 ms`
- `GET /api/v1/health`: p50 `5.4 ms`, p95 `7.89 ms`
- `GET /api/v1/readiness-report`: p50 `339.85 ms`, p95 `757.08 ms`
- `GET /api/v1/organizations`: p50 `25.7 ms`, p95 `33.73 ms`
- `GET /api/v1/pipelines`: p50 `27.92 ms`, p95 `42.8 ms`

## 3. Security Tooling Status
- **Verified Automated Controls:** Argon2id, JWT rotation/reuse revocation, RBAC, composite tenant FKs, SSRF guardrails, path-traversal guardrails, HMAC webhook verification, HTTP security headers, secret redaction.
- **Unavailable Host Scanners:** `trivy`, `gitleaks`, `semgrep`, `checkov`, `cosign`, `syft` binaries are not installed on the host and remain unverified as live CLI executions.
