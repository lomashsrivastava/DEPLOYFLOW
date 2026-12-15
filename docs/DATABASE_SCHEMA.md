# DEPLOYFLOW — Database Schema Design

> [!NOTE]
> **Authoritative Schema Reference**: [DATABASE_SCHEMA_REVIEW.md](file:///e:/Workplace/Active%20Projects/DEPLOYFLOW/docs/DATABASE_SCHEMA_REVIEW.md) (Finalized **23-table** schema implemented in Phase 1).  
> **Historical Evolution**: The initial Phase 0 draft below proposed 18 tables. During the Phase 0 architecture review, 5 tables were added (`refresh_tokens`, `webhook_deliveries`, `pipeline_stage_executions`, `deployment_approvals`, `environment_secrets`), native PostgreSQL enums were replaced with `VARCHAR` + `CHECK` constraints (`native_enum=False`), composite `(id, organization_id)` foreign keys were added for DB-level tenant isolation, and a partial unique index `UNIQUE(environment_id) WHERE is_current = true` was added to `releases`.

PostgreSQL 16 relational schema managed via SQLAlchemy 2.0 and Alembic migrations. All sensitive fields (OAuth tokens, webhook secrets, environment secrets) are stored encrypted at rest using application-level symmetric encryption (`MultiFernet`).

---

## Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o{ organization_members : belongs_to
    organizations ||--o{ organization_members : has
    organizations ||--o{ github_integrations : owns
    organizations ||--o{ repositories : owns
    organizations ||--o{ deployment_environments : defines
    repositories ||--o{ pipelines : configures
    pipelines ||--o{ pipeline_stages : contains
    pipelines ||--o{ pipeline_executions : triggers
    pipeline_executions ||--o{ pipeline_job_logs : produces
    pipeline_executions ||--o{ container_images : builds
    pipeline_executions ||--o{ security_scans : runs
    deployment_environments ||--o{ deployments : targets
    container_images ||--o{ deployments : deploys
    deployments ||--o{ releases : promotes
    deployments ||--o{ rollback_records : recovers_from
    organizations ||--o{ infrastructure_plans : manages
    organizations ||--o{ notifications : dispatches
    organizations ||--o{ audit_events : logs
```

---

## Core Tables (18 Models)

1. **`users`**
   - `id` (UUID, PK), `email` (unique, indexed), `full_name`, `password_hash`, `is_active`, `is_superuser`, `created_at`, `updated_at`.
2. **`organizations`**
   - `id` (UUID, PK), `name`, `slug` (unique, indexed), `owner_id` (FK -> `users.id`), `created_at`.
3. **`organization_members`**
   - `id` (UUID, PK), `organization_id` (FK -> `organizations.id`), `user_id` (FK -> `users.id`), `role` (`admin` | `developer`), `created_at`. Unique index on `(organization_id, user_id)`.
4. **`github_integrations`**
   - `id` (UUID, PK), `organization_id` (FK), `user_id` (FK), `github_account_login`, `encrypted_access_token`, `token_scopes`, `expires_at`, `created_at`.
5. **`repositories`**
   - `id` (UUID, PK), `organization_id` (FK), `github_repo_id` (bigint, indexed), `full_name` (`owner/repo`), `default_branch`, `is_private`, `webhook_id`, `encrypted_webhook_secret`, `last_synced_at`.
6. **`pipelines`**
   - `id` (UUID, PK), `organization_id` (FK), `repository_id` (FK), `name`, `branch`, `build_command`, `test_command`, `dockerfile_path`, `registry_target`, `security_scan_enabled`, `target_environment_id` (FK), `deployment_target` (`docker_compose` | `linux` | `kubernetes` | `helm`), `is_active`, `created_by` (FK -> `users.id`), `created_at`.
7. **`pipeline_stages`**
   - `id` (UUID, PK), `pipeline_id` (FK), `stage_order` (int), `name` (e.g., checkout, install, lint, unit_test, integration_test, code_quality, security_scan, docker_build, registry_publish, deploy, health_check), `command`, `timeout_seconds`, `continue_on_error`.
8. **`pipeline_executions`**
   - `id` (UUID, PK), `pipeline_id` (FK, indexed), `trigger_type` (`manual` | `webhook_push` | `webhook_pr` | `retry`), `commit_sha`, `commit_message`, `branch`, `github_run_id` (bigint, nullable), `status` (`queued` | `running` | `success` | `failed` | `cancelled`), `started_at`, `finished_at`, `duration_seconds`, `triggered_by` (FK -> `users.id`, nullable), `error_summary`.
9. **`pipeline_job_logs`**
   - `id` (UUID, PK), `execution_id` (FK, indexed), `stage_name`, `status`, `log_output` (text, secret-redacted), `started_at`, `finished_at`.
10. **`container_images`**
    - `id` (UUID, PK), `organization_id` (FK), `execution_id` (FK, nullable), `repository_name`, `image_name`, `tag`, `commit_sha`, `digest` (`sha256:...`, indexed), `registry` (`ghcr.io` | `local`), `size_bytes`, `vulnerability_status` (`pending` | `clean` | `warnings` | `critical`), `sbom_json` (JSONB), `created_at`.
11. **`deployment_environments`**
    - `id` (UUID, PK), `organization_id` (FK), `name` (`development` | `testing` | `staging` | `production`), `url`, `requires_approval` (bool), `config_json` (JSONB), `encrypted_secrets_json` (text), `health_check_url`, `created_at`. Unique index on `(organization_id, name)`.
12. **`deployments`**
    - `id` (UUID, PK), `organization_id` (FK), `environment_id` (FK, indexed), `image_id` (FK -> `container_images.id`), `target_type` (`docker_compose` | `linux` | `kubernetes` | `helm`), `status` (`pending_approval` | `approved` | `deploying` | `healthy` | `failed` | `rolled_back`), `approved_by` (FK -> `users.id`, nullable), `deployed_by` (FK -> `users.id`), `started_at`, `finished_at`, `health_check_passed` (bool), `failure_reason`.
13. **`releases`**
    - `id` (UUID, PK), `organization_id` (FK), `environment_id` (FK), `deployment_id` (FK), `version_tag`, `image_digest`, `is_current` (bool), `promoted_from_release_id` (FK -> `releases.id`, nullable), `created_at`.
14. **`rollback_records`**
    - `id` (UUID, PK), `organization_id` (FK), `environment_id` (FK), `failed_deployment_id` (FK -> `deployments.id`), `restored_release_id` (FK -> `releases.id`), `trigger_mode` (`automatic` | `manual`), `reason`, `status` (`in_progress` | `succeeded` | `failed`), `executed_by` (FK -> `users.id`, nullable), `created_at`, `completed_at`.
15. **`security_scans`**
    - `id` (UUID, PK), `organization_id` (FK), `execution_id` (FK, nullable), `image_id` (FK, nullable), `scanner` (`gitleaks` | `trivy` | `sonarqube` | `checkov`), `scan_type` (`secrets` | `dependencies` | `image` | `iac` | `code_quality`), `status` (`passed` | `failed` | `error`), `critical_count`, `high_count`, `medium_count`, `low_count`, `findings_json` (JSONB), `created_at`.
16. **`infrastructure_plans`**
    - `id` (UUID, PK), `organization_id` (FK), `environment_id` (FK, nullable), `workspace_name`, `terraform_dir`, `action` (`fmt` | `validate` | `plan` | `apply`), `status` (`pending_approval` | `approved` | `succeeded` | `failed`), `plan_output` (text), `approved_by` (FK -> `users.id`, nullable), `created_by` (FK -> `users.id`), `created_at`.
17. **`notifications`**
    - `id` (UUID, PK), `organization_id` (FK), `channel` (`email` | `slack`), `event_type` (`deployment_success` | `pipeline_failure` | `rollback` | `security_alert`), `recipient`, `payload_json` (JSONB), `status` (`pending` | `sent` | `failed`), `error_message`, `created_at`.
18. **`audit_events`**
    - `id` (UUID, PK), `organization_id` (FK, nullable), `actor_user_id` (FK, nullable), `action`, `resource_type`, `resource_id`, `ip_address`, `metadata_json` (JSONB), `created_at` (indexed).
