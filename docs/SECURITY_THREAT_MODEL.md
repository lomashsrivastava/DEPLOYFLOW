# DEPLOYFLOW — Security Threat Model

## 1. Threat Model Scope
Covers authentication, multi-tenant RBAC, secret encryption, GitHub OAuth & webhooks, Celery worker execution, Docker/Terraform/Kubernetes tooling, and observability log pipelines.

---

## 2. Critical Threats & Required Mitigations

| ID | Category | Threat / Vulnerability | Severity | Required Mitigation |
| :--- | :--- | :--- | :--- | :--- |
| **T-01** | **Auth / Sessions** | Refresh token theft or replay after logout | **High** | Store SHA-256 hash of refresh tokens in `refresh_tokens`; implement token-family rotation and revoke entire family on reuse detection. Short-lived access JWTs (15 min). |
| **T-02** | **Auth / RBAC** | Cross-tenant IDOR (Org A user accessing Org B pipeline/secret) | **Critical** | Enforce `organization_id` membership check in FastAPI dependency layer on every resource endpoint; never trust client-supplied `organization_id` without DB verification. |
| **T-03** | **Crypto / Keys** | Single Fernet key cannot be rotated without breaking existing secrets | **High** | Use `cryptography.fernet.MultiFernet` supporting comma-separated keys in `ENCRYPTION_KEYS` (primary key encrypts, older keys decrypt during rotation). |
| **T-04** | **GitHub OAuth** | OAuth CSRF / authorization code interception | **High** | Generate cryptographically random `state` bound to user session/short-lived Redis entry (TTL 5 min) + PKCE (`code_challenge` / `code_verifier`) on OAuth flow. |
| **T-05** | **Webhooks** | Forged payloads or replay attacks | **High** | Verify `X-Hub-Signature-256` with `hmac.compare_digest`; enforce `webhook_deliveries` unique `(repository_id, delivery_id)` to block replays/duplicates. |
| **T-06** | **SSRF** | Health check URL or Slack webhook targeting internal metadata/services (`169.254.169.254`, `127.0.0.1`, Redis/Postgres) | **Critical** | Resolve DNS before connecting, block RFC1918/loopback/link-local IPs by default (`ipaddress.ip_address.is_private`), disable HTTP redirects on health-check probes, and use an explicit allowlist for local Docker Compose targets. |
| **T-07** | **Command Injection** | User-supplied build commands, branch names, or Terraform vars executing arbitrary shell | **Critical** | API never runs shell commands. Worker uses `subprocess.run(argv, shell=False)` with strict regex allowlists for branches/tags/workspace names. Real builds run in GitHub Actions. |
| **T-08** | **Path Traversal** | Malicious `dockerfile_path` or `terraform_dir` escaping workspace (`../../etc/passwd`) | **High** | Canonicalize with `Path(base, user_path).resolve()` and assert `.is_relative_to(base.resolve())`. Reject symlinks pointing outside workspace. |
| **T-09** | **Docker Socket** | Mounting `/var/run/docker.sock` gives root-equivalent host access | **Critical** | Never expose Docker socket to API or untrusted user inputs. Only the `worker` service (if Docker builds are enabled) accesses Docker via validated, fixed-template build tasks; prefer Buildx/rootless or GitHub Actions for untrusted repos. |
| **T-10** | **Terraform Execution** | `terraform apply` or malicious `.tf` `external` data source running arbitrary code on worker | **High** | Run `terraform fmt`/`validate`/`plan` inside ephemeral, non-privileged container or isolated temp dir with `-lock=false` / no host secrets mounted; require explicit `admin` approval before `apply`; block `external` provider in policy checks (Checkov). |
| **T-11** | **Log Leakage** | Secrets printed in pipeline logs, API exceptions, or Loki | **High** | Central `SecretRedactor` filter on Python logging, Celery task outputs, and Grafana Alloy pipeline scrubbing `ghp_`, `gho_`, `Bearer `, `AKIA`, and all decrypted `environment_secrets` values. |

---

## 3. Security Verification Checklist (Mandatory Before Release)
- [ ] All endpoints protected by JWT + organization RBAC dependency.
- [ ] `Argon2id` password hashing verified in auth tests.
- [ ] `MultiFernet` encrypt/decrypt + rotation unit tested.
- [ ] Webhook HMAC + `delivery_id` replay tests passing.
- [ ] SSRF private-IP blocking unit tested.
- [ ] Path traversal rejection unit tested.
- [ ] Zero secrets in `docker-compose.yml` or git-tracked files (verified by Gitleaks).
