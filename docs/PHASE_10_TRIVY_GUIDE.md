# DEPLOYFLOW — Trivy Container & Dependency Scanning Guide

- **Endpoint**: `POST /api/v1/security/scans?org_id=<uuid>` with `scanner: "trivy"`, `scan_type: "image"` (or `"dependencies"`), and `image_id`.
- **Behavior**: Validates the target `ContainerImage` belongs to the organization, executes under `_SCAN_SEMAPHORE = Semaphore(1)`, deduplicates findings into `vulnerabilities` via `(organization_id, image_digest, cve_id, package_name)`, and updates `container_images.vulnerability_status`.
- **Local Development**: When `trivy` binary is not installed locally, `simulate_findings` or empty simulated mode records `"execution_mode": "simulated"`.
