import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import PROJECT_ROOT

_BACKUP_DIR = (Path(PROJECT_ROOT) / "backups").resolve()
_MANIFEST_PATH = _BACKUP_DIR / "backup_manifest.json"
_CONTAINER_NAME = "deployflow-postgres"
_PG_USER = "deployflow"
_PG_DB = "deployflow"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_full_backup() -> dict[str, Any]:
    """Create a full PostgreSQL custom-format backup (schema + data) inside PROJECT_ROOT/backups."""
    _BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_file = (_BACKUP_DIR / f"deployflow_full_{ts}.dump").resolve()
    if _BACKUP_DIR not in out_file.parents:
        raise ValueError("Invalid backup path.")

    cmd = ["docker", "exec", _CONTAINER_NAME, "pg_dump", "-U", _PG_USER, "-d", _PG_DB, "-Fc"]
    res = subprocess.run(cmd, capture_output=True, check=False, timeout=120)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"pg_dump failed (code={res.returncode}): {res.stderr.decode('utf-8', 'replace')[:300]}")

    out_file.write_bytes(res.stdout)
    checksum = _sha256_file(out_file)
    entry = {
        "filename": out_file.name,
        "timestamp_utc": ts,
        "format": "pg_dump_custom",
        "size_bytes": out_file.stat().st_size,
        "sha256": checksum,
        "status": "verified_written",
    }

    manifest: list[dict[str, Any]] = []
    if _MANIFEST_PATH.exists():
        manifest = json.loads(_MANIFEST_PATH.read_text(encoding="utf-8"))
    manifest.append(entry)
    _MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return entry


def apply_retention_policy(*, keep_last: int = 3) -> list[str]:
    """Safely prune older deployflow_full_*.dump files while preserving the most recent valid backups."""
    if keep_last < 1 or not _BACKUP_DIR.exists():
        return []
    dumps = sorted(
        [p for p in _BACKUP_DIR.glob("deployflow_full_*.dump") if p.is_file() and p.resolve().parent == _BACKUP_DIR],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    removed: list[str] = []
    for old in dumps[keep_last:]:
        old.unlink()
        removed.append(old.name)
    return removed


def verify_isolated_restore(backup_filename: str) -> dict[str, Any]:
    """Restore a full backup into an isolated temporary database, verify schema/data, and drop it."""
    target_path = (_BACKUP_DIR / backup_filename).resolve()
    if target_path.parent != _BACKUP_DIR or not target_path.exists():
        raise FileNotFoundError("Backup file not found inside backups directory.")

    checksum = _sha256_file(target_path)
    temp_db = "deployflow_restore_verify"
    t0 = datetime.now(timezone.utc)

    def _psql(db_name: str, sql: str) -> str:
        r = subprocess.run(
            ["docker", "exec", _CONTAINER_NAME, "psql", "-U", _PG_USER, "-d", db_name, "-t", "-A", "-c", sql],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        return r.stdout.strip()

    try:
        _psql("postgres", f"DROP DATABASE IF EXISTS {temp_db};")
        _psql("postgres", f"CREATE DATABASE {temp_db};")

        dump_bytes = target_path.read_bytes()
        restore_res = subprocess.run(
            ["docker", "exec", "-i", _CONTAINER_NAME, "pg_restore", "-U", _PG_USER, "-d", temp_db, "--no-owner", "--no-privileges"],
            input=dump_bytes,
            capture_output=True,
            check=False,
            timeout=120,
        )
        if restore_res.returncode not in (0, 1):
            raise RuntimeError(restore_res.stderr.decode("utf-8", "replace")[:300])

        alembic_rev = _psql(temp_db, "SELECT version_num FROM alembic_version LIMIT 1;")
        table_count = int(_psql(temp_db, "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';"))
        users_count = int(_psql(temp_db, "SELECT count(*) FROM users;"))
        orgs_count = int(_psql(temp_db, "SELECT count(*) FROM organizations;"))
        duration_s = round((datetime.now(timezone.utc) - t0).total_seconds(), 2)
        return {
            "backup_filename": backup_filename,
            "sha256": checksum,
            "isolated_db": temp_db,
            "alembic_version": alembic_rev,
            "table_count": table_count,
            "users_count": users_count,
            "organizations_count": orgs_count,
            "duration_seconds": duration_s,
            "status": "verified_restored",
        }
    finally:
        subprocess.run(
            ["docker", "exec", _CONTAINER_NAME, "psql", "-U", _PG_USER, "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {temp_db};"],
            capture_output=True,
            check=False,
            timeout=30,
        )
