# DEPLOYFLOW — Security Model

1. **Authentication & Sessions:** Argon2id password hashing; HS256 JWT access tokens (`15m`); SHA-256 hashed refresh tokens with family rotation and reuse revocation; auth rate limiting (`20/min` default).
2. **Encryption at Rest:** `MultiFernet` (`ENCRYPTION_KEYS`, newest key first for encryption, historical keys retained for decryption) protecting GitHub tokens, environment secrets, cluster credentials, and webhook secrets.
3. **Multi-Tenant Isolation:** Every organization-scoped query filters by `organization_id` validated against `OrganizationMember`, reinforced by PostgreSQL composite foreign keys `(parent_id, organization_id)`.
4. **RBAC & Approval Controls:** Role checks (`viewer` < `developer` < `admin` < `owner`) on all protected routes; production approvals reject self-approval.
5. **Governance & Security Gates:** `enforce_governance_policies` (`audit`, `warn`, `block`) and `evaluate_security_gate` enforced across release promotion, deployment creation, rollback, GitOps reconciliation, and progressive promotion.
6. **OIDC & PKCE Hardening:** Redis-backed one-time `state` (`300s` TTL, atomic `getdel`), RFC 7636 PKCE `S256`, and `PyJWT` `RS256`/`ES256`/`PS256` JWKS verification (rejecting `alg=none`).
7. **Input, SSRF & Command Safety:** Zero `shell=True` subprocess calls; outbound URLs validated against private/loopback/link-local ranges (`app/security/ssrf.py`); path containment enforced on build contexts and template generation; secrets redacted from logs and AI inputs via `redact_secrets`.
8. **HTTP Security Headers:** `CorrelationMiddleware` enforces `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and `Content-Security-Policy`.
