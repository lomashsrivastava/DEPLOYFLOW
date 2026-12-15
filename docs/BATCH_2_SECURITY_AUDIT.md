# DEPLOYFLOW — Batch 2 Security Audit (Phases 11–15)

- **Tenant Isolation**: Composite `(id, organization_id)` foreign keys enforced across all new Phase 12–15 tables (`gitops_*`, `progressive_*`, `artifact_provenances`, `artifact_trust_decisions`, `preview_environments`).
- **Path Traversal & SSRF**: Relative path validation in `gitops_service.py` rejects `..` and absolute paths; `validate_outbound_url` remains enforced on external URLs.
- **Security Gate Enforcement**: `evaluate_security_gate` enforced at release promotion, rollback, standard deployment creation/approval, Kubernetes/Helm deployment, GitOps reconciliation, Progressive Delivery creation/promotion, Supply-Chain Trust evaluation (`audit`/`warn`/`block`), and Preview provisioning.
- **Fork PR Isolation**: `preview_service.py` enforces `secrets_isolated=True` and restricts fork PRs to `mock_sandbox`.
- **No `shell=True`**: All capability checks and workers use argument arrays without shell interpolation.
