# DEPLOYFLOW — Stage 8 Recovery & Regression Test Report

**Date:** 2026-12-15

## 1. Regression & Coverage Expansion (`backend/tests/test_recovery_regression_expansion.py`)
Added targeted tests covering:
- `test_governance_boundary_enforcement_across_release_and_deployment`: Verifies `GovernancePolicy` (`block` mode) blocks production deployments lacking an SBOM (`409 Conflict`), durably records `GovernancePolicyDecision`, and isolates policies per organization.
- `test_oidc_pkce_and_jwks_signature_verification`: Generates an RSA keypair + JWK, verifies RS256 ID token + JWKS `kid` + `nonce` + `azp`, rejects state replay (`400`), and rejects unsigned `alg=none` tokens (`400`).
- `test_celery_operational_health_states_and_idempotent_lock`: Verifies `configured`/`unavailable` when missing heartbeats, `stale` when >600s old, and `skipped: lock_held` when Redis distributed lock is held.
- `test_catalog_3_node_cycle_and_repo_ownership`: Verifies cross-org repository rejection (`404`), 3-node dependency cycle detection (`422`), and tenant isolation.

## 2. Frontend & Build Verification
- `vitest run --run`: `19` test files, `36` tests passed.
- `tsc --noEmit`: Passed with 0 errors.
- `npm run build`: Passed (`1639` modules transformed in `7.20s`).
