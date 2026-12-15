# DEPLOYFLOW — Demo Guide

Run the repeatable 17-step end-to-end demonstration using safe synthetic data:

```powershell
cd backend
..\.venv\Scripts\python.exe ..\scripts\run_portfolio_demo.py
```

The script verifies all 17 portfolio capabilities (Auth/RBAC, GitHub/Webhooks, CI Pipelines, Immutable Images/SBOM, Security Gates, Approvals, Mock Deployment, Releases, GitOps Drift, Canary Progressive Delivery, Governance Blocking, Audit Events, DORA/FinOps, Deterministic AI Redaction, and Service Catalog Golden-Path Generation) and explicitly prints `[REAL]` vs `[SIMULATED]` for each step.
