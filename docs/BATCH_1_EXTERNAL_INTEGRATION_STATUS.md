# DEPLOYFLOW — Batch 1 External Integration Status

## 1. Capability Detection Endpoint
`GET /api/v1/security/capabilities` dynamically checks installed executables (`shutil.which` + `subprocess.run(..., shell=False, timeout=3)`) and environment configuration.

## 2. Host Integration Matrix

| Tool / Provider | Available on Host? | Execution Mode | Notes |
|---|---|---|---|
| `trivy` | No | `simulated` | CLI not on PATH; simulated fallback active. |
| `gitleaks` | No | `simulated` | CLI not on PATH; simulated fallback active. |
| `semgrep` | No | `simulated` | CLI not on PATH; simulated fallback active. |
| `checkov` | No | `simulated` | CLI not on PATH; simulated fallback active. |
| `cosign` | No | `simulated` | CLI not on PATH; `simulated_cosign_attestation` recorded. |
| `terraform` | No | `simulated` | CLI not on PATH; HCL policy & simulated plan/state active. |
| `helm` | No | `simulated` | CLI not on PATH; simulated Helm lifecycle active. |
| `syft` | No | `simulated` | CLI not on PATH; JSON SBOM generator fallback active. |
| `kubectl` | Yes (`C:\Program Files\Docker\Docker\resources\bin\kubectl.EXE`) | `real` (client binary) | Cluster deployment worker remains simulated to avoid running local k8s on 16 GB host. |
| `docker` | Yes (`C:\Program Files\Docker\Docker\resources\bin\docker.EXE`) | `real` (client binary) | Docker Desktop engine running (`core` profile). |
| `slack` / `smtp` | No (`SLACK_WEBHOOK_URL` / `SMTP_HOST` unset) | `simulated` | Cooldown-deduplicated DB records persisted; no external webhook/email sent. |
