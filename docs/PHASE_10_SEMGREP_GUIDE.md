# DEPLOYFLOW — Semgrep SAST Scanning Guide

- **Endpoint**: `POST /api/v1/security/scans?org_id=<uuid>` with `scanner: "semgrep"`, `scan_type: "sast"`.
- **Behavior**: Records SAST findings into `security_scans` and `vulnerabilities` with organization scoping and immutable audit event `security.scan.executed`.
