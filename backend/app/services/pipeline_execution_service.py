import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.models.github import GitHubIntegration, Repository
from app.models.identity import User
from app.models.pipeline import Pipeline, PipelineExecution, PipelineStageExecution
from app.security.crypto import decrypt_secret
from app.services.audit_service import record_audit_event
from app.services.github_client import GitHubAPIError, GitHubClient
from app.services.pipeline_service import get_pipeline

TERMINAL_STATUSES = {"success", "failure", "failed", "cancelled", "timed_out"}


def map_github_run_status(gh_status: str | None, conclusion: str | None) -> str:
    if gh_status in ("queued", "waiting", "requested", "pending"):
        return "pending"
    if gh_status == "in_progress":
        return "in_progress"
    if gh_status == "completed":
        if conclusion == "success":
            return "success"
        if conclusion in ("cancelled", "skipped"):
            return "cancelled"
        if conclusion == "timed_out":
            return "timed_out"
        if conclusion == "action_required":
            return "action_required"
        return "failure"
    return "unknown"


def _parse_dt(val: str | None) -> datetime | None:
    if not val:
        return None
    try:
        return datetime.fromisoformat(val.replace("Z", "+00:00"))
    except ValueError:
        return None


def _get_org_token(db: Session, organization_id: uuid.UUID) -> str:
    integ = (
        db.query(GitHubIntegration)
        .filter(
            GitHubIntegration.organization_id == organization_id,
            GitHubIntegration.status == "connected",
        )
        .order_by(GitHubIntegration.updated_at.desc())
        .first()
    )
    if integ is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active GitHub integration found for this organization.",
        )
    token = decrypt_secret(integ.encrypted_access_token)
    if not token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="GitHub token is empty.")
    return token


def dispatch_pipeline_run(
    db: Session,
    *,
    organization_id: uuid.UUID,
    pipeline_id: uuid.UUID,
    branch: str | None,
    inputs: dict[str, str],
    actor: User,
    ip_address: str | None = None,
    github_client: GitHubClient | None = None,
) -> PipelineExecution:
    pipeline = get_pipeline(db, organization_id=organization_id, pipeline_id=pipeline_id)
    if not pipeline.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Pipeline is disabled.")
    if pipeline.workflow_status not in ("published", "out_of_sync") or not pipeline.workflow_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Workflow must be published to GitHub before dispatching a run.",
        )

    repo = (
        db.query(Repository)
        .filter(Repository.id == pipeline.repository_id, Repository.organization_id == organization_id)
        .first()
    )
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found.")

    token = _get_org_token(db, organization_id)
    ref = (branch or pipeline.branch).strip()
    workflow_ref: str | int = pipeline.github_workflow_id or pipeline.workflow_path.split("/")[-1]

    execution = PipelineExecution(
        organization_id=organization_id,
        pipeline_id=pipeline.id,
        repository_id=repo.id,
        trigger_type="workflow_dispatch",
        branch=ref,
        github_workflow_id=pipeline.github_workflow_id,
        status="dispatching",
        triggered_by=actor.id,
        started_at=datetime.now(timezone.utc),
    )
    db.add(execution)
    db.flush()

    client = github_client or GitHubClient()
    try:
        client.dispatch_workflow(
            token,
            full_name=repo.full_name,
            workflow_id_or_file=workflow_ref,
            ref=ref,
            inputs=inputs or None,
        )
        runs = client.list_workflow_runs(
            token, full_name=repo.full_name, workflow_id_or_file=workflow_ref, branch=ref, per_page=5
        )
        if runs:
            latest = runs[0]
            execution.github_run_id = int(latest["id"])
            execution.github_run_attempt = int(latest.get("run_attempt") or 1)
            execution.commit_sha = latest.get("head_sha")
            execution.workflow_url = latest.get("html_url")
            execution.status = map_github_run_status(latest.get("status"), latest.get("conclusion"))
        else:
            execution.status = "pending"

        record_audit_event(
            db,
            action="pipeline.run_dispatched",
            resource_type="pipeline_execution",
            resource_id=str(execution.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={"pipeline_id": str(pipeline.id), "branch": ref, "github_run_id": execution.github_run_id},
        )
        db.commit()
    except GitHubAPIError as exc:
        execution.status = "failure"
        execution.error_summary = exc.message
        execution.finished_at = datetime.now(timezone.utc)
        record_audit_event(
            db,
            action="pipeline.run_dispatch_failed",
            resource_type="pipeline_execution",
            resource_id=str(execution.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={"error": exc.message},
        )
        db.commit()
        raise HTTPException(
            status_code=exc.status_code if exc.status_code in (401, 403, 404, 422, 429) else 502,
            detail=exc.message,
        ) from exc

    db.refresh(execution)
    return execution


def get_execution(
    db: Session, *, organization_id: uuid.UUID, run_id: uuid.UUID
) -> PipelineExecution:
    execution = (
        db.query(PipelineExecution)
        .filter(
            PipelineExecution.id == run_id,
            PipelineExecution.organization_id == organization_id,
        )
        .first()
    )
    if execution is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline execution not found.")
    return execution


def list_pipeline_runs(
    db: Session, *, organization_id: uuid.UUID, pipeline_id: uuid.UUID
) -> list[PipelineExecution]:
    get_pipeline(db, organization_id=organization_id, pipeline_id=pipeline_id)
    return (
        db.query(PipelineExecution)
        .filter(
            PipelineExecution.organization_id == organization_id,
            PipelineExecution.pipeline_id == pipeline_id,
        )
        .order_by(PipelineExecution.created_at.desc())
        .all()
    )


def sync_execution_status(
    db: Session,
    *,
    organization_id: uuid.UUID,
    run_id: uuid.UUID,
    github_client: GitHubClient | None = None,
) -> PipelineExecution:
    execution = get_execution(db, organization_id=organization_id, run_id=run_id)
    if execution.status in TERMINAL_STATUSES:
        return execution

    pipeline = get_pipeline(db, organization_id=organization_id, pipeline_id=execution.pipeline_id)
    repo = (
        db.query(Repository)
        .filter(Repository.id == pipeline.repository_id, Repository.organization_id == organization_id)
        .first()
    )
    if repo is None:
        return execution

    token = _get_org_token(db, organization_id)
    client = github_client or GitHubClient()

    if execution.github_run_id is None:
        workflow_ref = pipeline.github_workflow_id or (
            pipeline.workflow_path.split("/")[-1] if pipeline.workflow_path else ""
        )
        if not workflow_ref:
            return execution
        runs = client.list_workflow_runs(
            token, full_name=repo.full_name, workflow_id_or_file=workflow_ref, branch=execution.branch, per_page=5
        )
        if runs:
            latest = runs[0]
            execution.github_run_id = int(latest["id"])
            execution.github_run_attempt = int(latest.get("run_attempt") or 1)
            execution.commit_sha = latest.get("head_sha")
            execution.workflow_url = latest.get("html_url")

    if execution.github_run_id is not None:
        gh_run = client.get_workflow_run(token, full_name=repo.full_name, run_id=execution.github_run_id)
        new_status = map_github_run_status(gh_run.get("status"), gh_run.get("conclusion"))
        if execution.status not in TERMINAL_STATUSES:
            execution.status = new_status
        execution.workflow_url = gh_run.get("html_url") or execution.workflow_url
        execution.commit_sha = gh_run.get("head_sha") or execution.commit_sha
        started = _parse_dt(gh_run.get("run_started_at"))
        updated = _parse_dt(gh_run.get("updated_at"))
        if started:
            execution.started_at = started
        if new_status in TERMINAL_STATUSES and updated:
            execution.finished_at = updated
            if execution.started_at:
                execution.duration_seconds = max(0, int((updated - execution.started_at).total_seconds()))

        gh_jobs = client.list_workflow_run_jobs(token, full_name=repo.full_name, run_id=execution.github_run_id)
        for idx, job_data in enumerate(gh_jobs, start=1):
            gh_job_id = int(job_data["id"])
            existing_job = (
                db.query(PipelineStageExecution)
                .filter(
                    PipelineStageExecution.execution_id == execution.id,
                    PipelineStageExecution.organization_id == organization_id,
                    PipelineStageExecution.github_job_id == gh_job_id,
                )
                .first()
            )
            job_status = map_github_run_status(job_data.get("status"), job_data.get("conclusion"))
            if existing_job is None:
                existing_job = PipelineStageExecution(
                    organization_id=organization_id,
                    execution_id=execution.id,
                    github_job_id=gh_job_id,
                    stage_order=idx,
                    stage_name=str(job_data.get("name") or f"job-{idx}"),
                    job_name=str(job_data.get("name") or f"job-{idx}"),
                    runner_name=job_data.get("runner_name"),
                    status=job_status,
                    conclusion=job_data.get("conclusion"),
                    html_url=job_data.get("html_url"),
                    started_at=_parse_dt(job_data.get("started_at")),
                    finished_at=_parse_dt(job_data.get("completed_at")),
                )
                db.add(existing_job)
            else:
                existing_job.status = job_status
                existing_job.conclusion = job_data.get("conclusion")
                existing_job.runner_name = job_data.get("runner_name")
                existing_job.started_at = _parse_dt(job_data.get("started_at"))
                existing_job.finished_at = _parse_dt(job_data.get("completed_at"))

    db.commit()
    db.refresh(execution)
    return execution


def list_execution_jobs(
    db: Session, *, organization_id: uuid.UUID, run_id: uuid.UUID
) -> list[PipelineStageExecution]:
    get_execution(db, organization_id=organization_id, run_id=run_id)
    return (
        db.query(PipelineStageExecution)
        .filter(
            PipelineStageExecution.execution_id == run_id,
            PipelineStageExecution.organization_id == organization_id,
        )
        .order_by(PipelineStageExecution.stage_order.asc())
        .all()
    )


def get_job_logs_redacted(
    db: Session,
    *,
    organization_id: uuid.UUID,
    job_record_id: uuid.UUID,
    github_client: GitHubClient | None = None,
) -> dict[str, str]:
    job = (
        db.query(PipelineStageExecution)
        .filter(
            PipelineStageExecution.id == job_record_id,
            PipelineStageExecution.organization_id == organization_id,
        )
        .first()
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline job not found.")
    if job.github_job_id is None:
        return {"job_id": str(job.id), "logs": "No GitHub Actions job ID linked yet."}

    execution = get_execution(db, organization_id=organization_id, run_id=job.execution_id)
    pipeline = get_pipeline(db, organization_id=organization_id, pipeline_id=execution.pipeline_id)
    repo = (
        db.query(Repository)
        .filter(Repository.id == pipeline.repository_id, Repository.organization_id == organization_id)
        .first()
    )
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found.")

    token = _get_org_token(db, organization_id)
    client = github_client or GitHubClient()
    try:
        raw_logs = client.get_job_logs(token, full_name=repo.full_name, job_id=job.github_job_id)
        return {"job_id": str(job.id), "logs": redact_secrets(raw_logs)}
    except GitHubAPIError as exc:
        raise HTTPException(
            status_code=exc.status_code if exc.status_code in (401, 403, 404) else 502,
            detail=exc.message,
        ) from exc


def cancel_execution(
    db: Session,
    *,
    organization_id: uuid.UUID,
    run_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
    github_client: GitHubClient | None = None,
) -> PipelineExecution:
    execution = get_execution(db, organization_id=organization_id, run_id=run_id)
    if execution.status in TERMINAL_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Execution is already in a terminal state.",
        )

    if execution.github_run_id is not None:
        pipeline = get_pipeline(db, organization_id=organization_id, pipeline_id=execution.pipeline_id)
        repo = db.query(Repository).filter(Repository.id == pipeline.repository_id).first()
        if repo is not None:
            token = _get_org_token(db, organization_id)
            client = github_client or GitHubClient()
            try:
                client.cancel_workflow_run(token, full_name=repo.full_name, run_id=execution.github_run_id)
            except GitHubAPIError as exc:
                raise HTTPException(status_code=502, detail=exc.message) from exc

    execution.status = "cancelled"
    execution.finished_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        action="pipeline.run_cancelled",
        resource_type="pipeline_execution",
        resource_id=str(execution.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(execution)
    return execution


def rerun_execution(
    db: Session,
    *,
    organization_id: uuid.UUID,
    run_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
    github_client: GitHubClient | None = None,
) -> PipelineExecution:
    old_exec = get_execution(db, organization_id=organization_id, run_id=run_id)
    pipeline = get_pipeline(db, organization_id=organization_id, pipeline_id=old_exec.pipeline_id)
    repo = db.query(Repository).filter(Repository.id == pipeline.repository_id).first()
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found.")

    if old_exec.github_run_id is not None:
        token = _get_org_token(db, organization_id)
        client = github_client or GitHubClient()
        try:
            client.rerun_workflow_run(token, full_name=repo.full_name, run_id=old_exec.github_run_id)
        except GitHubAPIError as exc:
            raise HTTPException(status_code=502, detail=exc.message) from exc

    new_exec = PipelineExecution(
        organization_id=organization_id,
        pipeline_id=pipeline.id,
        repository_id=repo.id,
        trigger_type="retry",
        branch=old_exec.branch,
        commit_sha=old_exec.commit_sha,
        github_workflow_id=old_exec.github_workflow_id,
        github_run_id=old_exec.github_run_id,
        github_run_attempt=old_exec.github_run_attempt + 1,
        status="pending",
        triggered_by=actor.id,
        started_at=datetime.now(timezone.utc),
    )
    db.add(new_exec)
    db.flush()
    record_audit_event(
        db,
        action="pipeline.run_rerun",
        resource_type="pipeline_execution",
        resource_id=str(new_exec.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"previous_run_id": str(old_exec.id)},
    )
    db.commit()
    db.refresh(new_exec)
    return new_exec
