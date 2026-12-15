# DEPLOYFLOW — Phase 2 Security Audit

## Verified Security Controls
- **OAuth 2.0 + PKCE `S256` + One-Time State**: `state` stored in Redis with TTL (`GITHUB_OAUTH_STATE_TTL=300`) and consumed atomically via `GETDEL`. Re-use, expiry, or mismatch is rejected (`400`).
- **Open-Redirect Prevention**: `validate_safe_redirect_url` enforces exact scheme + netloc match with `FRONTEND_URL`.
- **Encrypted Token & Webhook Secret Storage**: `MultiFernet` encrypts both `github_integrations.encrypted_access_token` and `repositories.encrypted_webhook_secret`. Neither is ever returned in API responses or audit metadata.
- **Raw-Body HMAC-SHA256 Verification**: `verify_github_signature` computes HMAC-SHA256 over the exact raw `await request.body()` bytes using `hmac.compare_digest`. Missing/invalid signatures return `401` and log `webhook.signature_rejected`.
- **Durable Replay Protection**: PostgreSQL `UNIQUE(repository_id, delivery_id)` on `webhook_deliveries` prevents duplicate/concurrent replay processing.
- **SSRF Protection**: `validate_outbound_url` enforces HTTPS, host allowlists (`api.github.com`, `github.com`), DNS resolution before connect, private/loopback/link-local IP rejection, `follow_redirects=False`, timeouts, and `5 MiB` response cap.
- **RBAC & Tenant Isolation**: Only `owner`/`admin` can connect/disconnect integrations or register/remove webhooks; `developer`+ can sync; `viewer` is read-only. Cross-org access returns `403`.
