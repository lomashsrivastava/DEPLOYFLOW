# DEPLOYFLOW — Backup & Disaster Recovery

1. **Full Backup (`app/services/backup_service.py`):** Uses `pg_dump -Fc` to capture schema + data into `backups/deployflow_full_<UTC>.dump` with SHA-256 verification recorded in `backups/backup_manifest.json`.
2. **Retention:** `apply_retention_policy(keep_last=3)` safely prunes older dumps inside `backups/` only.
3. **Isolated Restore Verification:** `verify_isolated_restore(filename)` restores into temporary DB `deployflow_restore_verify`, checks `alembic_version`, table count (`70`), and row counts, then drops `deployflow_restore_verify`.
4. **Encryption Key Recovery:** Store `ENCRYPTION_KEYS` separately from database dumps. Keep historical keys appended after the newest active key for decryption compatibility.
5. **Targets (Not Guarantees):** Target RPO: 24h; Target RTO: < 15m (observed isolated restore duration: `119.12s`).
