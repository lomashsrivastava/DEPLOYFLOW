# DEPLOYFLOW — Production Security Checklist

- [x] Non-root containers (`deployflow` user in `backend/Dockerfile`)
- [x] Argon2id password hashing & JWT refresh-token rotation + reuse revocation
- [x] `MultiFernet` encryption at rest for tokens, environment secrets, and cluster credentials
- [x] PostgreSQL composite foreign keys `(id, organization_id)` for tenant isolation
- [x] HTTP security headers (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`, `CSP`)
- [x] Zero `shell=True` subprocess calls & SSRF URL validation
- [x] Redis-backed OIDC PKCE `S256` & `PyJWT` JWKS verification
- [x] Execution-boundary governance enforcement (`release`, `deployment`, `rollback`, `gitops`, `progressive`)
- [ ] TLS/HTTPS certificate termination at public load balancer (pending public hosting)
- [ ] Live external OAuth/GHCR/IdP credentials configured (pending production secrets)
