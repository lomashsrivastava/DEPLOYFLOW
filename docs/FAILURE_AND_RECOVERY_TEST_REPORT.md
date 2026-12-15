# DEPLOYFLOW — Stage 6 Failure, Recovery & Security Test Report

**Date:** 2026-12-15  
**Test File:** `backend/tests/test_stage6_failure_recovery_security.py` + existing Phase 1–20 suites

## 1. Tested Scenarios & Observed Outcomes

| Scenario | Observed Behavior | Evidence |
|---|---|---|
| Invalid login | `401 Unauthorized` | `test_stage6_failure_recovery_security.py` |
| Expired access token | `401 Unauthorized` | `test_stage6_failure_recovery_security.py` |
| Invalid refresh token | `401 Unauthorized` | `test_stage6_failure_recovery_security.py` |
| Revoked session after logout | `204 No Content` on logout; `401` on reuse | `test_stage6_failure_recovery_security.py` |
| Unauthorized API request | `401 Unauthorized` | `test_stage6_failure_recovery_security.py` |
| Cross-tenant data access | `403 Forbidden` / `404 Not Found` | `test_stage6_failure_recovery_security.py` |
| Missing permission (RBAC) | `403 Forbidden` | `test_auth_rbac_security.py`, `test_github_phase2.py` |
| Invalid webhook signature | `400`/`401`/`404` rejected | `test_stage6_failure_recovery_security.py`, `test_github_phase2.py` |
| Duplicate webhook delivery | `200` with `status="duplicate"`, no duplicate sync | `test_batch2_closure.py` |
| Governance policy denial | `409 Conflict` + durable `GovernancePolicyDecision` | `test_recovery_regression_expansion.py` |
| SSRF attempt (`169.254.169.254`) | Rejected (`404`/`422`) | `test_stage6_failure_recovery_security.py`, `test_github_phase2.py` |
| Path traversal (`../escape`) | Rejected (`422 Unprocessable Entity`) | `test_stage6_failure_recovery_security.py`, `test_gitops_phase12.py` |
| Celery lock contention & stale Beat | Skips with `skipped="lock_held"`, reports `stale` | `test_recovery_regression_expansion.py` |
| Backup & isolated restore | `pg_dump -Fc` restored into `deployflow_restore_verify` (`119.12s`) | `docs/PHASE_20_BACKUP_RESTORE_REPORT.md` |
