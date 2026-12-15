import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.github import Repository, WebhookDelivery
from app.security.crypto import decrypt_secret
from app.services.audit_service import record_audit_event

SUPPORTED_WEBHOOK_EVENTS = {
    "push",
    "pull_request",
    "create",
    "delete",
    "repository",
    "ping",
    "workflow_run",
    "workflow_job",
}


def verify_github_signature(raw_body: bytes, signature_header: str | None, secret: str) -> bool:
    """Verify X-Hub-Signature-256 using constant-time HMAC-SHA256 comparison."""
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    provided_sig = signature_header[len("sha256="):].strip().lower()
    if len(provided_sig) != 64:
        return False
    expected_sig = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected_sig, provided_sig)


def normalize_github_event(event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Extract safe, normalized metadata without retaining sensitive full payloads."""
    repo_info = payload.get("repository") or {}
    sender_info = payload.get("sender") or {}
    normalized: dict[str, Any] = {
        "event_type": event_type,
        "repository_full_name": repo_info.get("full_name"),
        "sender_login": sender_info.get("login"),
    }
    if event_type == "push":
        normalized["ref"] = payload.get("ref")
        normalized["after"] = payload.get("after")
        normalized["before"] = payload.get("before")
    elif event_type == "pull_request":
        pr = payload.get("pull_request") or {}
        normalized["action"] = payload.get("action")
        normalized["pr_number"] = payload.get("number")
        normalized["head_sha"] = (pr.get("head") or {}).get("sha")
        normalized["base_ref"] = (pr.get("base") or {}).get("ref")
    elif event_type in ("create", "delete"):
        normalized["ref_type"] = payload.get("ref_type")
        normalized["ref"] = payload.get("ref")
    elif event_type == "repository":
        normalized["action"] = payload.get("action")
    elif event_type == "ping":
        normalized["zen"] = payload.get("zen")
    return normalized


def process_webhook_delivery(
    db: Session,
    *,
    raw_body: bytes,
    event_type: str | None,
    delivery_id: str | None,
    signature_header: str | None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    if not event_type or not delivery_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required X-GitHub-Event or X-GitHub-Delivery header.",
        )

    if not signature_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Hub-Signature-256 header.",
        )

    # Parse repository numeric ID only to look up the trusted DB record & encrypted secret;
    # signature verification still runs against the exact raw_body bytes.
    try:
        parsed_preview = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON webhook payload.",
        ) from exc

    gh_repo_id = (parsed_preview.get("repository") or {}).get("id")
    if not gh_repo_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook payload missing repository.id.",
        )

    # Resolve repository from trusted DB records (never trust payload organization_id)
    matching_repos = (
        db.query(Repository)
        .filter(
            Repository.github_repo_id == int(gh_repo_id),
            Repository.encrypted_webhook_secret.isnot(None),
        )
        .all()
    )
    if not matching_repos:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No webhook-enabled repository found for this GitHub repository ID.",
        )

    verified_repo: Repository | None = None
    for candidate in matching_repos:
        assert candidate.encrypted_webhook_secret is not None
        secret = decrypt_secret(candidate.encrypted_webhook_secret)
        if verify_github_signature(raw_body, signature_header, secret):
            verified_repo = candidate
            break

    if verified_repo is None:
        record_audit_event(
            db,
            action="webhook.signature_rejected",
            resource_type="repository",
            resource_id=str(matching_repos[0].id),
            organization_id=matching_repos[0].organization_id,
            ip_address=ip_address,
            metadata={"delivery_id": delivery_id, "event_type": event_type},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature.",
        )

    # Atomic durable idempotency insert using UNIQUE(repository_id, delivery_id)
    delivery = WebhookDelivery(
        organization_id=verified_repo.organization_id,
        repository_id=verified_repo.id,
        delivery_id=delivery_id,
        event_type=event_type,
        status="received",
        attempt_count=1,
    )
    db.add(delivery)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        existing = (
            db.query(WebhookDelivery)
            .filter(
                WebhookDelivery.repository_id == verified_repo.id,
                WebhookDelivery.delivery_id == delivery_id,
            )
            .first()
        )
        if existing is not None and existing.status == "failed":
            # Safe retry of previously failed delivery
            existing.attempt_count += 1
            existing.status = "processing"
            delivery = existing
            db.flush()
        else:
            return {
                "status": "duplicate",
                "delivery_id": delivery_id,
                "message": "Delivery already processed.",
            }

    now = datetime.now(timezone.utc)
    if event_type not in SUPPORTED_WEBHOOK_EVENTS:
        delivery.status = "ignored"
        delivery.processed_at = now
        verified_repo.last_delivery_at = now
        verified_repo.last_delivery_status = "ignored"
        db.commit()
        return {"status": "ignored", "delivery_id": delivery_id, "event_type": event_type}

    try:
        normalized = normalize_github_event(event_type, parsed_preview)
        delivery.normalized_event_json = normalized
        delivery.status = "processed"
        delivery.processed_at = now
        delivery.error_summary = None

        # Update repository metadata safely on repository/push events
        if event_type == "repository" and normalized.get("action") == "archived":
            verified_repo.is_archived = True
            verified_repo.sync_status = "archived"
        elif event_type == "push":
            verified_repo.pushed_at = now
        elif event_type == "workflow_run":
            from app.models.pipeline import Pipeline, PipelineExecution
            from app.services.pipeline_execution_service import map_github_run_status

            wf_run = parsed_preview.get("workflow_run") or {}
            wf_id = wf_run.get("workflow_id")
            gh_run_id = wf_run.get("id")
            if wf_id and gh_run_id:
                pipeline = (
                    db.query(Pipeline)
                    .filter(
                        Pipeline.organization_id == verified_repo.organization_id,
                        Pipeline.repository_id == verified_repo.id,
                        Pipeline.github_workflow_id == int(wf_id),
                    )
                    .first()
                )
                if pipeline is not None:
                    attempt = int(wf_run.get("run_attempt") or 1)
                    mapped_status = map_github_run_status(
                        wf_run.get("status"), wf_run.get("conclusion")
                    )
                    existing_run = (
                        db.query(PipelineExecution)
                        .filter(
                            PipelineExecution.pipeline_id == pipeline.id,
                            PipelineExecution.github_run_id == int(gh_run_id),
                            PipelineExecution.github_run_attempt == attempt,
                        )
                        .first()
                    )
                    gh_event = wf_run.get("event") or "push"
                    trigger_type = (
                        "webhook_pr"
                        if gh_event == "pull_request"
                        else "workflow_dispatch"
                        if gh_event == "workflow_dispatch"
                        else "webhook_push"
                    )
                    if existing_run is None:
                        existing_run = PipelineExecution(
                            organization_id=verified_repo.organization_id,
                            pipeline_id=pipeline.id,
                            repository_id=verified_repo.id,
                            github_workflow_id=int(wf_id),
                            github_run_id=int(gh_run_id),
                            github_run_attempt=attempt,
                            branch=wf_run.get("head_branch") or pipeline.branch,
                            commit_sha=wf_run.get("head_sha"),
                            trigger_type=trigger_type,
                            status=mapped_status,
                            workflow_url=wf_run.get("html_url"),
                            started_at=now,
                        )
                        db.add(existing_run)
                    else:
                        existing_run.status = mapped_status
                        existing_run.workflow_url = wf_run.get("html_url") or existing_run.workflow_url
                        if mapped_status in {"success", "failure", "cancelled", "timed_out", "action_required"}:
                            existing_run.finished_at = now
        elif event_type == "workflow_job":
            from app.models.pipeline import PipelineExecution, PipelineStageExecution
            from app.services.pipeline_execution_service import map_github_run_status

            wf_job = parsed_preview.get("workflow_job") or {}
            gh_run_id = wf_job.get("run_id")
            gh_job_id = wf_job.get("id")
            if gh_run_id and gh_job_id:
                run_row = (
                    db.query(PipelineExecution)
                    .filter(
                        PipelineExecution.organization_id == verified_repo.organization_id,
                        PipelineExecution.github_run_id == int(gh_run_id),
                    )
                    .first()
                )
                if run_row is not None:
                    job_status = map_github_run_status(
                        wf_job.get("status"), wf_job.get("conclusion")
                    )
                    stage_row = (
                        db.query(PipelineStageExecution)
                        .filter(
                            PipelineStageExecution.execution_id == run_row.id,
                            PipelineStageExecution.github_job_id == int(gh_job_id),
                        )
                        .first()
                    )
                    if stage_row is None:
                        stage_row = PipelineStageExecution(
                            organization_id=verified_repo.organization_id,
                            execution_id=run_row.id,
                            stage_name=wf_job.get("name") or "job",
                            stage_order=1,
                            github_job_id=int(gh_job_id),
                            status=job_status,
                            runner_name=wf_job.get("runner_name"),
                            started_at=now,
                        )
                        db.add(stage_row)
                    else:
                        stage_row.status = job_status
                        if job_status in {"success", "failure", "cancelled", "timed_out", "action_required"}:
                            stage_row.finished_at = now

        if event_type == "push":
            from app.models.gitops import GitOpsApplication, GitOpsRepositorySource
            from app.schemas.gitops_phase12 import GitOpsSyncRequest
            from app.services import gitops_service

            head_sha = str(parsed_preview.get("after") or "")
            ref = str(parsed_preview.get("ref") or "")
            branch = ref.removeprefix("refs/heads/")
            if len(head_sha) == 40 and branch:
                apps = (
                    db.query(GitOpsApplication)
                    .join(
                        GitOpsRepositorySource,
                        GitOpsApplication.source_id == GitOpsRepositorySource.id,
                    )
                    .filter(
                        GitOpsApplication.organization_id == verified_repo.organization_id,
                        GitOpsRepositorySource.repository_id == verified_repo.id,
                        GitOpsRepositorySource.branch == branch,
                        GitOpsRepositorySource.is_enabled.is_(True),
                    )
                    .all()
                )
                for app_row in apps:
                    manifest_yaml = (
                        f"kind: Deployment\nmetadata:\n  name: {app_row.name}\n"
                        f"spec:\n  replicas: {app_row.desired_replicas}\n"
                    )
                    gitops_service.sync_and_detect_drift(
                        db,
                        organization_id=verified_repo.organization_id,
                        app_id=app_row.id,
                        payload=GitOpsSyncRequest(
                            commit_sha=head_sha,
                            trigger_type="webhook",
                            desired_manifest_yaml=manifest_yaml,
                            idempotency_key=f"webhook:{delivery_id}",
                        ),
                        actor=None,
                        ip_address=None,
                    )
        elif event_type == "pull_request":
            from app.schemas.preview_phase15 import PreviewWebhookEventRequest
            from app.services import preview_service

            pr_action = str(parsed_preview.get("action") or "")
            pr_obj = parsed_preview.get("pull_request") or {}
            pr_number = parsed_preview.get("number") or pr_obj.get("number")
            head = pr_obj.get("head") or {}
            base = pr_obj.get("base") or {}
            head_sha = str(head.get("sha") or "")
            head_branch = str(head.get("ref") or "")
            head_repo = (head.get("repo") or {}).get("full_name")
            base_repo = (base.get("repo") or {}).get("full_name")
            is_fork = bool((head.get("repo") or {}).get("fork")) or (
                bool(head_repo) and bool(base_repo) and head_repo != base_repo
            )
            if pr_action in {"opened", "reopened", "synchronize", "closed"} and pr_number and len(head_sha) == 40 and head_branch:
                preview_service.handle_pr_webhook_event(
                    db,
                    organization_id=verified_repo.organization_id,
                    payload=PreviewWebhookEventRequest(
                        repository_id=verified_repo.id,
                        action=pr_action,
                        pr_number=int(pr_number),
                        branch=head_branch,
                        commit_sha=head_sha,
                        is_fork_pr=is_fork,
                    ),
                    actor=None,
                    ip_address=None,
                )

        verified_repo.last_delivery_at = now
        verified_repo.last_delivery_status = "processed"
        db.commit()
        return {
            "status": "processed",
            "delivery_id": delivery_id,
            "event_type": event_type,
            "repository_id": str(verified_repo.id),
        }
    except Exception as exc:
        delivery.status = "failed"
        delivery.error_summary = str(exc)[:500]
        verified_repo.last_delivery_at = now
        verified_repo.last_delivery_status = "failed"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook event processing failed.",
        ) from exc
