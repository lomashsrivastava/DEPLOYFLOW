# DEPLOYFLOW — Gitleaks Secret Scanning Guide

- **Endpoint**: `POST /api/v1/security/scans?org_id=<uuid>` with `scanner: "gitleaks"`, `scan_type: "secrets"`.
- **Redaction**: All finding titles and descriptions are sanitized with `redact_secrets()` before database persistence so leaked tokens (e.g., `ghp_...`, `sk-...`) are never stored in plaintext.
- **Policy Integration**: When `SecurityPolicy.require_secret_scan` is enabled, any open `gitleaks` finding blocks `evaluate_security_gate` and release promotion.
