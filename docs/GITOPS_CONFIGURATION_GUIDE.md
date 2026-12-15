# DEPLOYFLOW — GitOps Configuration Guide
Register `GitOpsPolicy` (`manual`, `automatic`, `report_only`), create `GitOpsApplication` with validated relative repository path, and trigger `POST /api/v1/gitops/applications/{id}/sync` with a 40-char commit SHA.
