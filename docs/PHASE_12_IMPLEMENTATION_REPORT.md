# DEPLOYFLOW — Phase 12 Implementation Report (GitOps & Drift Reconciliation)

- **Migration**: `8be3048be3b0` (`gitops_repository_sources`, `gitops_policies`, `gitops_environment_bindings`, `gitops_applications`, `gitops_syncs`, `gitops_resource_states`, `gitops_drift_records`, `gitops_reconciliations`).
- **Backend**: `gitops_phase12.py`, `gitops_service.py`, `api/v1/gitops.py`.
- **Frontend**: `GitOpsPage.tsx`, `GitOpsApplicationDetailsPage.tsx`.
- **Execution Mode**: Simulated reconciliation (`execution_mode = "simulated"`) when no live Kubernetes cluster is attached.
