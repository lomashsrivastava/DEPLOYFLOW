# DEPLOYFLOW — Stage 2 Real GitHub Integration Test Report

**Date:** 2026-12-15  
**Target Public Repository:** `https://github.com/pallets/markupsafe` (`BSD-3-Clause`, `main`, commit `4e111271b1494995708a9e878a10829b5e10c7ba`)

## 1. Current GitHub Configuration Audit
- `GITHUB_CLIENT_ID`: `<EMPTY / NOT SET>` in `.env`
- `GITHUB_CLIENT_SECRET`: `<EMPTY / NOT SET>` in `.env`
- `GITHUB_OAUTH_CALLBACK_URL`: defaults to `http://127.0.0.1:8000/api/v1/integrations/github/callback`
- `GITHUB_WEBHOOK_CALLBACK_URL`: `<EMPTY / NOT SET>`
- `GHCR_TOKEN`: `<EMPTY / NOT SET>`
- `git remote -v`: None configured

## 2. Verification Results
- **Read-Only Public Repo Inspection & Unit Tests (`REAL AND VERIFIED`):** Cloned `pallets/markupsafe` at `4e111271b1494995708a9e878a10829b5e10c7ba` into `.cache/real_repo_test/markupsafe` and executed `pytest`: **`39 passed, 41 skipped in 0.58s`**.
- **Live GitHub OAuth & Third-Party Webhooks (`UNAVAILABLE / BLOCKED`):** Cannot execute live OAuth or install webhooks without user-owned GitHub OAuth App credentials and repository admin permissions.
- **DEPLOYFLOW Webhook HMAC, Deduplication & Event Processing (`SIMULATED`):** Verified locally in `test_github_phase2.py`, `test_batch2_closure.py`, and `scripts/run_portfolio_demo.py`.

## 3. GitHub App / OAuth Setup Requirements
1. Create a GitHub OAuth App (or GitHub App) with Authorization Callback URL `https://<your-domain>/api/v1/integrations/github/callback`.
2. Set `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` in `.env`.
3. Configure repository/organization webhook URL `https://<your-domain>/api/v1/webhooks/github` with `application/json`, HMAC-SHA256 secret, and events (`push`, `pull_request`, `workflow_run`, `workflow_job`).
