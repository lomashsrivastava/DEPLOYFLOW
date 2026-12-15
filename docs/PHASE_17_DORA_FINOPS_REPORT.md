# DEPLOYFLOW — Phase 17 DORA Metrics & FinOps Report
- **Migration**: `9b6e168d7b77` (`finops_budgets`, `finops_cost_records`).
- **DORA Metrics**: Computed directly from `deployments`, `pipeline_executions`, and `rollback_records`, returning `None` when sample size is 0.
- **FinOps**: Distinguishes `estimated`, `actual`, and `sample_import` cost records with budget threshold alerts and idle-CPU recommendations.
- **Tests**: `test_analytics_phase17.py` & `Phase17Analytics.test.tsx`.
