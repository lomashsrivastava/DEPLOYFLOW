# DEPLOYFLOW — Security Policy & Exception Guide

## 1. Policies (`security_policies`)
- `block_critical_vulns` (bool)
- `max_high_vulns` (int)
- `require_sbom` (bool)
- `require_verified_digest` (bool)
- `require_signed_image` (bool)
- `require_secret_scan` (bool)
- `require_iac_scan` (bool)

## 2. Time-Bounded Exceptions (`security_policy_exceptions`)
- Scoped by `scope_type` (`image`, `repository`, `release`, `environment`) and `scope_id`.
- Requires `reason` and `expires_in_days` (1–90 days); expired exceptions are ignored automatically by `evaluate_security_gate`.

## 3. Gate Evaluation
- `POST /api/v1/security/gates/evaluate?org_id=<uuid>`
- Automatically invoked by `release_service.promote_release`.
