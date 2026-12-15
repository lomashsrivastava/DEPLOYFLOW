# DEPLOYFLOW — Stage 4 Real GitHub Repository Integration Test Report

**Date:** 2026-12-15  
**Target Public Repository:** `https://github.com/pallets/markupsafe`  
**License:** `BSD-3-Clause`  
**Default Branch:** `main`  
**Exact Commit SHA:** `4e111271b1494995708a9e878a10829b5e10c7ba`

## 1. Pre-Clone Inspection & Read-Only Checkout
- **Status:** `REAL AND VERIFIED`
- Verified via GitHub public REST API (`705` stars, `BSD-3-Clause`), inspected `pyproject.toml` (standard `setuptools` build, no suspicious install hooks, no secrets).
- Cloned `--depth 1` into isolated `.cache/real_repo_test/markupsafe`.

## 2. Real Pipeline & Unit Test Execution
- **Status:** `REAL AND VERIFIED` (local isolated Python execution)
- Executed `pytest -v .cache/real_repo_test/markupsafe/tests` with `PYTHONPATH=.cache/real_repo_test/markupsafe/src`:
  - **`39 passed, 41 skipped in 0.58s`** (41 skipped are optional uncompiled `_speedups` C extension variants).

## 3. GitHub OAuth, Webhooks & Third-Party Permissions
- **OAuth Authorization / App Installation on Third-Party Repo:** `UNAVAILABLE / BLOCKED` — `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` are unset in `.env`, and third-party repository settings cannot be modified.
- **Webhook HMAC Signature, Duplicate Deduplication, Invalid Signature & Event Processing:** `SIMULATED` (verified in DEPLOYFLOW via `test_github_phase2.py`, `test_batch2_closure.py`, and `scripts/run_portfolio_demo.py`).
