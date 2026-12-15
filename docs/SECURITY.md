# DEPLOYFLOW — Security Architecture Summary (Phases 1–10)

- **Authentication**: Argon2id password hashing, short-lived JWT access tokens, SHA-256 hashed refresh tokens with rotation and family reuse revocation.
- **Encryption at Rest**: `MultiFernet` with key rotation support for GitHub OAuth tokens, webhook secrets, environment secrets, Terraform state blobs, and Kubernetes cluster credentials.
- **SSRF & Input Safety**: Outbound URL validation (`validate_outbound_url`) with DNS resolution checks on webhook destinations, health checks, deployment targets, and Kubernetes API servers; `yaml.safe_load` without anchors/duplicates; no `shell=True`.
- **Supply Chain & Gates**: Full 40-char Git SHA tags, `ghcr.io/<owner>/<image>@sha256:<digest>` canonical references, SPDX/CycloneDX SBOMs, Cosign signature/provenance metadata, and server-side security gate enforcement.
- **Logging & Audit**: Automatic secret redaction (`redact_secrets`) and immutable `audit_events` for all privileged operations.
