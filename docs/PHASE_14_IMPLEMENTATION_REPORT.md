# DEPLOYFLOW — Phase 14 Implementation Report (Supply-Chain Security)
- **Migration**: `891ff4d7ae58` (`artifact_provenances`, `artifact_trust_decisions`).
- **Backend**: `supply_chain_phase14.py`, `supply_chain_service.py`, `api/v1/supply_chain.py`.
- **Frontend**: `ArtifactTrustPage.tsx`.
- **Honest Verification**: Marks `slsa_level_claimed = "SLSA_SIMULATED"` and `verification_status = "simulated"` when `cosign` binary is absent.
