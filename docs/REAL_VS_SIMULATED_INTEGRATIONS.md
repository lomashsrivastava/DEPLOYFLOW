# DEPLOYFLOW — Real vs. Simulated Integrations

See [INTEGRATION_CAPABILITIES.md](file:///E:/Workplace/Active%20Projects/DEPLOYFLOW/docs/INTEGRATION_CAPABILITIES.md) for the complete classification matrix.

### Truthfulness Guarantees
- **No fabricated DORA or FinOps numbers:** Empty organizations return `null` (`Unavailable` in UI), never `0`.
- **No silent AI safety scores:** Missing image, SBOM, or scan signals add explicit risk penalties.
- **No fake cluster/traffic claims:** GitOps reconciliations, progressive traffic shifts, and preview environments persist `execution_mode="simulated"` unless a live adapter is configured.
- **Dynamic Scheduler Health:** `/api/v1/readiness-report` inspects live Redis worker/Beat heartbeats rather than hardcoding `running`.
