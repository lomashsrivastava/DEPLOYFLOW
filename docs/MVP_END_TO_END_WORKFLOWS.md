# DEPLOYFLOW — MVP End-to-End Workflows

Covers Journeys A–H:
1. Auth, Refresh Rotation & Organization RBAC (`/api/v1/auth/*`, `/api/v1/organizations/*`)
2. GitHub OAuth PKCE, Repo Sync, Webhooks & Pipelines (`/api/v1/integrations/github/*`, `/api/v1/pipelines/*`)
3. Immutable SHA Builds, GHCR Digest & SBOM (`/api/v1/builds/*`, `/api/v1/images/*`)
4. Environments, Targets, Approvals & Multi-Target Deployments (`/api/v1/environments/*`, `/api/v1/deployments/*`)
5. Releases, Promotions, Health Checks & Rollbacks (`/api/v1/releases/*`, `/api/v1/rollbacks`)
6. Terraform & Kubernetes/Helm (`/api/v1/terraform/*`, `/api/v1/k8s/*`)
7. DevSecOps Scans, Policies, Gates & Cosign (`/api/v1/security/*`)
8. Observability Metrics, Logs, Alerts & SLOs (`/api/v1/observability/*`)
