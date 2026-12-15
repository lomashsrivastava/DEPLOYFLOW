# DEPLOYFLOW — Phase 1 Database Audit

- **Migration Revision**: `ba3d19c5df30_initial_23_table_schema` (applied cleanly via `alembic upgrade head`).
- **Total Core Tables Verified in PostgreSQL**: **23** (+ `alembic_version`).
  1. `users`
  2. `refresh_tokens`
  3. `organizations`
  4. `organization_members`
  5. `audit_events`
  6. `github_integrations`
  7. `repositories`
  8. `webhook_deliveries`
  9. `pipelines`
  10. `pipeline_stages`
  11. `pipeline_executions`
  12. `pipeline_stage_executions`
  13. `pipeline_job_logs`
  14. `container_images`
  15. `deployment_environments`
  16. `environment_secrets`
  17. `deployments`
  18. `deployment_approvals`
  19. `releases` (with partial unique index `uq_releases_current_per_env` on `environment_id WHERE is_current = true`)
  20. `rollback_records`
  21. `security_scans`
  22. `infrastructure_plans`
  23. `notifications`
- **Enum Strategy**: `VARCHAR` + `CHECK` constraints (`native_enum=False`) used across all status/role/target columns.
- **Deletion Policy**: `RESTRICT` on `deployments`, `releases`, `rollback_records`, `container_images`, and `audit_events`.
