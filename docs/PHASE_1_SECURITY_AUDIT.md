# DEPLOYFLOW — Phase 1 Security Audit

## Verified Controls
- **Argon2id Password Hashing**: Implemented in `backend/app/security/passwords.py` (`time_cost=2, memory_cost=65536, parallelism=2`).
- **JWT & Refresh Token Rotation**: 15-minute access JWTs; opaque refresh tokens stored only as SHA-256 digests (`refresh_tokens.token_hash`) with `family_id` reuse detection and automatic family revocation.
- **MultiFernet Encryption**: Implemented in `backend/app/security/crypto.py` supporting comma-separated keys for zero-downtime key rotation.
- **Organization-Scoped RBAC**: Every `/organizations/{org_id}/...` endpoint validates membership via `get_org_context` / `require_org_role`; self-role modification is blocked (`403`).
- **Database-Level Tenant Isolation**: Composite `(id, organization_id)` foreign keys prevent cross-tenant linking at the PostgreSQL layer (verified by `test_cross_organization_database_fk_violation`).
- **Rate Limiting & Log Redaction**: Sliding-window rate limiter on `/auth/*`; `SecretRedactionFilter` scrubs `Bearer`, `ghp_`, `AKIA`, and `password/token/secret` patterns.
- **Zero Hardcoded Secrets & No API Shell Execution**: `.env` is gitignored; API has no `subprocess` or Docker socket access.
