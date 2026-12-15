# DEPLOYFLOW — Database Schema Review & Finalization

## 1. Review of Initial 18-Table Design

The initial `DATABASE_SCHEMA.md` covers the core domain well, but an architectural review identified **5 missing tables**, **tenant-isolation gaps**, **PostgreSQL enum risks**, and **missing idempotency/token-rotation structures**.

---

## 2. Identified Gaps & Corrections

### A. Missing Entities (5 New Tables Recommended)
1. **`refresh_tokens`**:
   - *Gap*: JWT rotation requires tracking issued refresh token hashes (`token_hash`), family/parent IDs for reuse detection, `expires_at`, and `revoked_at`.
   - *Fix*: Add `refresh_tokens` linked to `users.id` (with cascade delete).
2. **`webhook_deliveries`**:
   - *Gap*: GitHub retries webhooks on transient errors. Without storing `X-GitHub-Delivery` UUIDs, duplicate `pipeline_executions` will be created.
   - *Fix*: Add `webhook_deliveries` with unique index on `(repository_id, delivery_id)` for idempotency.
3. **`pipeline_stage_executions`**:
   - *Gap*: `pipeline_executions` + `pipeline_job_logs` alone do not track per-stage status (`pending`, `running`, `success`, `failed`, `skipped`), `stage_order`, `started_at`, `finished_at`, and `exit_code` cleanly for the 11-stage UI visualizer.
   - *Fix*: Add `pipeline_stage_executions` referencing `pipeline_executions.id` and `pipeline_stages.id`.
4. **`deployment_approvals`**:
   - *Gap*: Storing only `approved_by` on `deployments` loses approval comments, rejection reasons, timestamps, and multi-approver auditability.
   - *Fix*: Add `deployment_approvals` (`deployment_id`, `reviewer_id`, `decision` [`approved` | `rejected`], `comment`, `decided_at`).
5. **`environment_secrets`**:
   - *Gap*: Storing all secrets in a single `encrypted_secrets_json` blob on `deployment_environments` prevents per-key versioning, rotation timestamps, masked UI display, and key-level audit logs.
   - *Fix*: Normalize into `environment_secrets` (`environment_id`, `key_name`, `encrypted_value`, `key_version`, `updated_by`, `updated_at`), with unique constraint on `(environment_id, key_name)`.

### B. Tenant Isolation & Foreign-Key Consistency
- **Issue**: Child tables (`pipeline_stages`, `pipeline_executions`, `pipeline_job_logs`, `deployments`, `releases`, `rollback_records`) should enforce organization-boundary integrity.
- **Correction**:
  - Keep `organization_id` (NOT NULL, indexed) on all top-level and operational tables (`repositories`, `pipelines`, `pipeline_executions`, `container_images`, `deployment_environments`, `deployments`, `releases`, `rollback_records`, `security_scans`, `infrastructure_plans`, `notifications`).
  - Enforce composite or application-level verified FKs so a `pipeline` in Org A can never reference a `repository` or `environment` in Org B.
  - Use `ON DELETE RESTRICT` for `releases`/`deployments`/`audit_events` (preserve compliance history) and `ON DELETE CASCADE` only for ephemeral/owned sub-records (`refresh_tokens`, `pipeline_stages`, `pipeline_job_logs`).

### C. PostgreSQL Enum Choices
- **Issue**: Native PostgreSQL `CREATE TYPE ... AS ENUM` types are painful to alter in Alembic migrations when adding new statuses or targets.
- **Correction**: Use `VARCHAR(32)` / `VARCHAR(64)` columns with **SQLAlchemy `Enum(..., native_enum=False)`** and **`CHECK` constraints** in PostgreSQL. This provides strict DB-level validation while keeping Alembic migrations trivial.

### D. Indexes & Uniqueness Constraints
- Add partial unique index on `releases (environment_id) WHERE is_current = true` so **at most one release can ever be marked current per environment** at the database level.
- Add composite index on `audit_events (organization_id, created_at DESC)` and `pipeline_executions (pipeline_id, started_at DESC)` for fast dashboard queries.
- Add unique index on `container_images (organization_id, image_name, digest)` to prevent duplicate digest records.

---

## 3. Finalized Schema Summary (23 Tables)

| Domain | Tables |
| :--- | :--- |
| **Identity & RBAC** | `users`, `refresh_tokens`, `organizations`, `organization_members`, `audit_events` |
| **GitHub & Webhooks** | `github_integrations`, `repositories`, `webhook_deliveries` |
| **CI/CD Pipelines** | `pipelines`, `pipeline_stages`, `pipeline_executions`, `pipeline_stage_executions`, `pipeline_job_logs` |
| **Images & Environments** | `container_images`, `deployment_environments`, `environment_secrets` |
| **Deployments & Rollback** | `deployments`, `deployment_approvals`, `releases`, `rollback_records` |
| **Security, IaC & Alerts** | `security_scans`, `infrastructure_plans`, `notifications` |
