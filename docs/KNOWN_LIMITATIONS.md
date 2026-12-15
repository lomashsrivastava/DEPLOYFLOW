# DEPLOYFLOW — Known Limitations

1. **16 GB RAM Windows 10 Host Constraints:** Only the Docker Compose `core` profile (`postgres`, `redis`) runs by default; `observability` (Prometheus/Loki/Grafana), SonarQube, and local Kubernetes clusters are disabled during ordinary development.
2. **External Security & IaC Binaries:** `trivy`, `gitleaks`, `semgrep`, `checkov`, `cosign`, `syft`, `terraform`, `helm`, and `opa` are not installed on the host and run in simulated/local mode.
3. **Optional Celery Worker/Beat:** The 5-minute preview TTL cleanup schedule (`cleanup-expired-previews-every-5m`) is registered in `celery_app.py`, but no live Celery worker process runs in the `core` profile; `/api/v1/readiness-report` reports `configured` / `unavailable` accordingly.
4. **External Cloud/IdP/LLM Services:** Live GitHub OAuth, GHCR push, external HashiCorp Vault, production OIDC IdP, Slack/SMTP, and external LLM APIs require credentials not bundled in the repository.
5. **Single-Host Backup Scope:** Full `pg_dump -Fc` backups and isolated restore verification target local `PROJECT_ROOT/backups/`; offsite/cloud object-storage replication is out of scope for this release.
