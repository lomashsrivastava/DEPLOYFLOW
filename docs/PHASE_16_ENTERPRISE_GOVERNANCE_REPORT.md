# DEPLOYFLOW — Phase 16 Enterprise Governance Report
- **Migration**: `7bf03806fa71` (`governance_policies`, `governance_policy_decisions`, `vault_secret_references`, `oidc_provider_configs`).
- **Policy-as-Code**: Deterministic `local` adapter + optional `opa` detection; supports `audit`, `warn`, `block` modes.
- **Vault KV v2**: Secret references and version rotation without plaintext secret storage.
- **OIDC**: PKCE, state/nonce/issuer/audience validation, and owner privilege escalation prevention (`allow_owner_mapping=False` by default).
- **Tests**: `test_governance_phase16.py` & `Phase16Governance.test.tsx`.
