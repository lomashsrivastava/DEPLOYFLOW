# DEPLOYFLOW — Security Architecture

> [!NOTE]
> **Aligned with Phase 0 Threat Model**: See [SECURITY_THREAT_MODEL.md](file:///e:/Workplace/Active%20Projects/DEPLOYFLOW/docs/SECURITY_THREAT_MODEL.md) for the complete T-01–T-11 threat matrix implemented in Phase 1 (`MultiFernet` key rotation, `refresh_tokens` family reuse detection, OAuth `state` + PKCE, `webhook_deliveries` replay protection, DNS-resolving SSRF checks, and `SecretRedactionFilter` log scrubbing).

## 1. Security Principles
DEPLOYFLOW is designed as a multi-tenant CI/CD control plane where untrusted code, third-party webhooks, and infrastructure changes must never compromise the host, API server, or secrets.

---

## 2. Authentication, Authorization & Session Security
- **Password Hashing**: `Argon2id` (via `passlib` / `argon2-cffi`) with per-user salts.
- **JWT Authentication**: Short-lived access tokens (HS256/RS256, configurable TTL) and refresh token rotation. Signing keys loaded from `.env` (never hardcoded).
- **RBAC**: Organization-scoped roles (`admin`, `developer`):
  - `developer`: View dashboards, trigger non-production pipelines, view logs/scans.
  - `admin`: Manage organization members, GitHub integrations, environment secrets, production deployment approvals, Terraform apply approvals, and system administration.
- **Audit Logging**: Every authentication event, role change, secret access, approval, deployment, and rollback is recorded in `audit_events`.

---

## 3. Secrets & Credential Protection
- **Encryption at Rest**: GitHub OAuth access tokens, webhook secrets, and environment-specific secrets are encrypted using `cryptography.fernet.Fernet` with a dedicated `ENCRYPTION_KEY` from `.env` before storing in PostgreSQL.
- **No GitHub Passwords**: GitHub integration uses OAuth 2.0 exclusively.
- **Log Redaction**: Both API/worker log formatters and Grafana Alloy pipelines scrub known secret patterns (Bearer tokens, `ghp_`, `gho_`, AWS keys, `ENCRYPTION_KEY`, environment secret values) before persistence or indexing.
- **Immutable Production Digests**: Production deployments reference exact `sha256` image digests verified in staging rather than mutable `:latest` tags.

---

## 4. Pipeline & Execution Isolation
- **No Direct Shell Execution in API**: FastAPI endpoints never call `subprocess` or `os.system` on user-supplied commands.
- **Controlled Execution Engine**: Initial pipeline execution dispatches workflows to **GitHub Actions** via authenticated API calls, avoiding unrestricted remote command execution on the control plane.
- **Worker Isolation**: Local validation/scanning tasks in Celery (`terraform validate/plan`, `trivy`, `gitleaks`, `checkov`) use parameterized argument lists (`shell=False`), strict path-traversal canonicalization (`Path.resolve().is_relative_to(WORKSPACE_ROOT)`), isolated temporary workspaces, and hard execution timeouts.
- **Docker Daemon Protection**: Untrusted users never receive raw Docker socket access. Container builds/inspections are mediated by validated worker tasks with fixed build contexts.

---

## 5. Network, Webhook & Input Security
- **Webhook Signature Verification**: All incoming GitHub webhooks verify `X-Hub-Signature-256` using constant-time HMAC-SHA256 comparison (`hmac.compare_digest`) against the repository's decrypted webhook secret.
- **SSRF Prevention**: Health check URLs and webhook/notification targets validate schemes (`http`/`https`) and block private/link-local/metadata IP ranges (`169.254.169.254`, etc.) unless explicitly allowlisted for local Docker Compose/kind testing.
- **Command Injection & Path Traversal Prevention**: Strict Pydantic input schemas, regex allowlists for branch names, image tags, and Terraform workspace names.
- **DevSecOps Gates**: Gitleaks, Trivy, Checkov, and SonarQube findings are surfaced accurately in the Security Reports dashboard; critical vulnerabilities are never suppressed to fake a passing pipeline.
