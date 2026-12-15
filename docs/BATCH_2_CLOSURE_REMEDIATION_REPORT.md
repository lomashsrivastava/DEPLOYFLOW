# DEPLOYFLOW — Batch 2 Closure Remediation Report

## 1. Webhook Lifecycle Integration
- Updated `backend/app/services/webhook_service.py`:
  - `push` events resolve the 40-char `after` commit SHA and branch, and invoke `gitops_service.sync_and_detect_drift` with `idempotency_key=f"webhook:{delivery_id}"` for matching `GitOpsApplication` records.
  - `pull_request` events (`opened`, `reopened`, `synchronize`, `closed`) invoke `preview_service.handle_pr_webhook_event` with immutable commit SHA and automatic `is_fork_pr` isolation.
- Preserves HMAC-SHA256 verification and `webhook_deliveries` replay deduplication.

## 2. Scheduled Preview TTL Cleanup
- Created `backend/app/workers/celery_app.py` and `backend/app/workers/tasks.py` (`cleanup_expired_previews_task` scheduled every 300s via Celery Beat).
- Updated `GET /api/v1/readiness-report` to report `scheduler` status (`optional_dependency_unavailable` when live Celery worker/beat is not started in `core` profile).

## 3. Verification
- `tests/test_batch2_closure.py`: Verified signed `push` -> GitOps sync, duplicate delivery deduplication (`duplicate_ignored`), signed fork `pull_request` -> isolated preview, and `cleanup_expired_previews_task()` execution.
