# DEPLOYFLOW — Batch 2 External Integration Status

- **Real Local Binaries Detected**: `docker`, `kubectl` (client CLI).
- **Simulated / Unavailable on Host**: `trivy`, `gitleaks`, `semgrep`, `checkov`, `cosign`, `terraform`, `helm`, `syft`, `slack`, `smtp`, and live Kubernetes/ingress traffic controllers.
- **Explicit Tracking**: `GET /api/v1/readiness-report` and `GET /api/v1/security/capabilities` report `real` vs `simulated` vs `unavailable` accurately; simulated Cosign/SLSA records are labeled `SLSA_SIMULATED` / `simulated`.
