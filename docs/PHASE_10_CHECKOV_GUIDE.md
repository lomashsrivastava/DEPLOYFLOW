# DEPLOYFLOW — Checkov IaC Scanning Guide

- **Endpoint**: `POST /api/v1/security/scans?org_id=<uuid>` with `scanner: "checkov"`, `scan_type: "iac"`.
- **Behavior**: Scans Terraform HCL / Kubernetes manifests and persists findings under the organization's `security_scans` and `vulnerabilities` tables.
