# DEPLOYFLOW — Data & Schema Coverage Report

**Date:** 2026-12-15  
**Alembic Head:** `f9b07778a95a`  
**Total PostgreSQL Tables (`public`):** `70` (`alembic_version` + `69` application tables)

## Full Backup & Isolated Restore Verification
- **Artifact:** `backups/deployflow_full_20261215T032431Z.dump` (`1,836,481` bytes, `pg_dump_custom`)
- **SHA-256:** `85805a481db511c593b6a28888538fc275a3e8ee887dba158e0a26cfe5133e89`
- **Isolated Restore DB:** `deployflow_restore_verify` (verified `70` tables, `alembic_version = f9b07778a95a`, `1,703` users, `1,793` organizations in `119.12s`, then dropped).
- **Schema-only Artifact:** `.cache/backup_verify/schema_backup.sql` (`359,442` bytes).
