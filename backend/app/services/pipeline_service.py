import base64
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.deployment import EnvironmentSecret
from app.models.github import GitHubIntegration, Repository
from app.models.identity import User
from app.models.pipeline import Pipeline, PipelineExecution, PipelineStage
from app.schemas.pipeline import (
    PipelineConfigDocument,
    PipelineCreateRequest,
    PipelineJobConfig,
    PipelineRepositoryRef,
    PipelineStageConfig,
    PipelineStepConfig,
    PipelineSummaryResponse,
    PipelineUpdateRequest,
    PipelineValidationResponse,
)
from app.security.crypto import decrypt_secret
from app.services.audit_service import record_audit_event
from app.services.github_client import GitHubAPIError, GitHubClient
from app.services.pipeline_yaml_service import (
    SafePipelineYAMLError,
    dump_pipeline_config_yaml,
    generate_github_actions_workflow,
    parse_and_validate_pipeline_yaml,
)


def _default_config_for_pipeline(
    *, name: str, pipeline_type: str, repository_id: uuid.UUID, branch: str
) -> PipelineConfigDocument:
    return PipelineConfigDocument(
        version="1",
        name=name,
        pipeline_type=pipeline_type,  # type: ignore[arg-type]
        repository=PipelineRepositoryRef(id=str(repository_id), branch=branch),
        stages=[
            PipelineStageConfig(
                name="lint",
                jobs=[
                    PipelineJobConfig(
                        name="code-lint",
                        runner="ubuntu-latest",
                        timeout_minutes=10,
                        steps=[
                            PipelineStepConfig(uses="actions/checkout@v4"),
                            PipelineStepConfig(name="Verify source", run="echo 'Linting source...'"),
                        ],
                    )
                ],
            ),
            PipelineStageConfig(
                name="test",
                needs=["lint"],
                jobs=[
                    PipelineJobConfig(
                        name="unit-tests",
                        runner="ubuntu-latest",
                        timeout_minutes=15,
                        steps=[
                            PipelineStepConfig(uses="actions/checkout@v4"),
                            PipelineStepConfig(name="Run tests", run="echo 'Running unit tests...'"),
                        ],
                    )
                ],
            ),
        ],
    )


def _allowed_org_secret_names(db: Session, organization_id: uuid.UUID) -> set[str]:
    rows = (
        db.query(EnvironmentSecret.key_name)
        .filter(EnvironmentSecret.organization_id == organization_id)
        .distinct()
        .all()
    )
    return {r[0] for r in rows}


def _resolve_config(
    *,
    name: str,
    pipeline_type: str,
    repository_id: uuid.UUID,
    branch: str,
    config: PipelineConfigDocument | None,
    config_yaml: str | None,
) -> tuple[PipelineConfigDocument, str]:
    if config_yaml is not None:
        try:
            parsed = parse_and_validate_pipeline_yaml(config_yaml)
        except SafePipelineYAMLError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        return parsed, dump_pipeline_config_yaml(parsed)

    if config is not None:
        return config, dump_pipeline_config_yaml(config)

    default_cfg = _default_config_for_pipeline(
        name=name, pipeline_type=pipeline_type, repository_id=repository_id, branch=branch
    )
    return default_cfg, dump_pipeline_config_yaml(default_cfg)


def _sync_pipeline_stages(db: Session, pipeline: Pipeline, config: PipelineConfigDocument) -> None:
    db.query(PipelineStage).filter(
        PipelineStage.pipeline_id == pipeline.id,
        PipelineStage.organization_id == pipeline.organization_id,
    ).delete()
    db.flush()

    for idx, stage in enumerate(config.stages, start=1):
        timeout_sec = max(j.timeout_minutes for j in stage.jobs) * 60
        db.add(
            PipelineStage(
                organization_id=pipeline.organization_id,
                pipeline_id=pipeline.id,
                stage_order=idx,
                name=stage.name,
                command=f"{len(stage.jobs)} job(s)",
                timeout_seconds=timeout_sec,
            )
        )


def list_pipelines(db: Session, *, organization_id: uuid.UUID) -> list[Pipeline]:
    return (
        db.query(Pipeline)
        .filter(Pipeline.organization_id == organization_id)
        .order_by(Pipeline.created_at.desc())
        .all()
    )


def get_pipeline(db: Session, *, organization_id: uuid.UUID, pipeline_id: uuid.UUID) -> Pipeline:
    pipeline = (
        db.query(Pipeline)
        .filter(Pipeline.id == pipeline_id, Pipeline.organization_id == organization_id)
        .first()
    )
    if pipeline is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline not found.")
    return pipeline


def create_pipeline(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: PipelineCreateRequest,
    actor: User,
    ip_address: str | None = None,
) -> Pipeline:
    repo = (
        db.query(Repository)
        .filter(Repository.id == payload.repository_id, Repository.organization_id == organization_id)
        .first()
    )
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found in this organization.",
        )

    cfg, canonical_yaml = _resolve_config(
        name=payload.name,
        pipeline_type=payload.pipeline_type,
        repository_id=repo.id,
        branch=payload.branch,
        config=payload.config,
        config_yaml=payload.config_yaml,
    )

    pipeline_id = uuid.uuid4()
    allowed_secrets = _allowed_org_secret_names(db, organization_id)
    try:
        generate_github_actions_workflow(str(pipeline_id), cfg, allowed_secret_names=allowed_secrets)
    except SafePipelineYAMLError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    pipeline = Pipeline(
        id=pipeline_id,
        organization_id=organization_id,
        repository_id=repo.id,
        name=payload.name.strip(),
        pipeline_type=payload.pipeline_type,
        branch=payload.branch.strip(),
        config_yaml=canonical_yaml,
        config_json=cfg.model_dump(mode="json", by_alias=True),
        workflow_path=f".github/workflows/deployflow-{pipeline_id}.yml",
        workflow_status="draft",
        workflow_version=1,
        created_by=actor.id,
    )
    db.add(pipeline)
    db.flush()
    _sync_pipeline_stages(db, pipeline, cfg)

    record_audit_event(
        db,
        action="pipeline.created",
        resource_type="pipeline",
        resource_id=str(pipeline.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": pipeline.name, "repository_id": str(repo.id)},
    )
    db.commit()
    db.refresh(pipeline)
    return pipeline


def update_pipeline(
    db: Session,
    *,
    organization_id: uuid.UUID,
    pipeline_id: uuid.UUID,
    payload: PipelineUpdateRequest,
    actor: User,
    ip_address: str | None = None,
) -> Pipeline:
    pipeline = get_pipeline(db, organization_id=organization_id, pipeline_id=pipeline_id)

    if payload.name is not None:
        pipeline.name = payload.name.strip()
    if payload.branch is not None:
        pipeline.branch = payload.branch.strip()
    if payload.is_active is not None:
        pipeline.is_active = payload.is_active

    if payload.config is not None or payload.config_yaml is not None:
        cfg, canonical_yaml = _resolve_config(
            name=pipeline.name,
            pipeline_type=pipeline.pipeline_type,
            repository_id=pipeline.repository_id,
            branch=pipeline.branch,
            config=payload.config,
            config_yaml=payload.config_yaml,
        )
        allowed_secrets = _allowed_org_secret_names(db, organization_id)
        try:
            generate_github_actions_workflow(str(pipeline.id), cfg, allowed_secret_names=allowed_secrets)
        except SafePipelineYAMLError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

        pipeline.config_yaml = canonical_yaml
        pipeline.config_json = cfg.model_dump(mode="json", by_alias=True)
        pipeline.workflow_version += 1
        if pipeline.workflow_status == "published":
            pipeline.workflow_status = "out_of_sync"
        _sync_pipeline_stages(db, pipeline, cfg)

    record_audit_event(
        db,
        action="pipeline.updated",
        resource_type="pipeline",
        resource_id=str(pipeline.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(pipeline)
    return pipeline


def delete_pipeline(
    db: Session,
    *,
    organization_id: uuid.UUID,
    pipeline_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
) -> None:
    pipeline = get_pipeline(db, organization_id=organization_id, pipeline_id=pipeline_id)
    has_runs = (
        db.query(PipelineExecution)
        .filter(
            PipelineExecution.pipeline_id == pipeline.id,
            PipelineExecution.organization_id == organization_id,
        )
        .first()
        is not None
    )
    if has_runs:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a pipeline with historical executions. Disable it instead.",
        )

    db.delete(pipeline)
    record_audit_event(
        db,
        action="pipeline.deleted",
        resource_type="pipeline",
        resource_id=str(pipeline_id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()


def validate_pipeline_payload(
    db: Session,
    *,
    organization_id: uuid.UUID,
    config: PipelineConfigDocument | None,
    config_yaml: str | None,
    pipeline_id: str = "preview",
) -> PipelineValidationResponse:
    try:
        if config_yaml is not None:
            parsed = parse_and_validate_pipeline_yaml(config_yaml)
        elif config is not None:
            parsed = config
        else:
            return PipelineValidationResponse(valid=False, errors=["Provide either config or config_yaml."])

        allowed_secrets = _allowed_org_secret_names(db, organization_id)
        gh_yaml = generate_github_actions_workflow(
            pipeline_id, parsed, allowed_secret_names=allowed_secrets
        )
        return PipelineValidationResponse(valid=True, errors=[], generated_workflow_yaml=gh_yaml)
    except SafePipelineYAMLError as exc:
        return PipelineValidationResponse(valid=False, errors=[str(exc)])


def get_yaml_preview(db: Session, *, organization_id: uuid.UUID, pipeline_id: uuid.UUID) -> str:
    pipeline = get_pipeline(db, organization_id=organization_id, pipeline_id=pipeline_id)
    if not pipeline.config_json:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Pipeline has no configuration.")
    cfg = PipelineConfigDocument.model_validate(pipeline.config_json)
    return generate_github_actions_workflow(str(pipeline.id), cfg)


def publish_pipeline_workflow(
    db: Session,
    *,
    organization_id: uuid.UUID,
    pipeline_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
    github_client: GitHubClient | None = None,
) -> Pipeline:
    pipeline = get_pipeline(db, organization_id=organization_id, pipeline_id=pipeline_id)
    repo = (
        db.query(Repository)
        .filter(Repository.id == pipeline.repository_id, Repository.organization_id == organization_id)
        .first()
    )
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked repository not found.")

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
    cfg = PipelineConfigDocument.model_validate(pipeline.config_json)
    allowed_secrets = _allowed_org_secret_names(db, organization_id)
    try:
        workflow_yaml = generate_github_actions_workflow(
            str(pipeline.id), cfg, allowed_secret_names=allowed_secrets
        )
    except SafePipelineYAMLError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    workflow_path = pipeline.workflow_path or f".github/workflows/deployflow-{pipeline.id}.yml"
    client = github_client or GitHubClient()
    try:
        existing = client.get_file_contents(
            token, full_name=repo.full_name, path=workflow_path, ref=pipeline.branch
        )
        existing_sha = existing.get("sha") if existing else None
        content_b64 = base64.b64encode(workflow_yaml.encode("utf-8")).decode("ascii")
        commit_res = client.create_or_update_file(
            token,
            full_name=repo.full_name,
            path=workflow_path,
            content_b64=content_b64,
            message=f"chore(deployflow): publish workflow v{pipeline.workflow_version} for {pipeline.name}",
            branch=pipeline.branch,
            sha=existing_sha,
        )
        commit_sha = (commit_res.get("commit") or {}).get("sha")

        workflows = client.list_workflows(token, full_name=repo.full_name)
        for wf in workflows:
            if wf.get("path") == workflow_path:
                pipeline.github_workflow_id = int(wf["id"])
                break

        pipeline.workflow_path = workflow_path
        pipeline.workflow_status = "published"
        pipeline.workflow_commit_sha = commit_sha

        record_audit_event(
            db,
            action="pipeline.workflow_published",
            resource_type="pipeline",
            resource_id=str(pipeline.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={"workflow_path": workflow_path, "commit_sha": commit_sha},
        )
        db.commit()
    except GitHubAPIError as exc:
        pipeline.workflow_status = "error"
        record_audit_event(
            db,
            action="pipeline.workflow_publish_failed",
            resource_type="pipeline",
            resource_id=str(pipeline.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={"error": exc.message},
        )
        db.commit()
        raise HTTPException(
            status_code=exc.status_code if exc.status_code in (401, 403, 404, 409, 422) else 502,
            detail=exc.message,
        ) from exc

    db.refresh(pipeline)
    return pipeline


def get_pipeline_summary(db: Session, *, organization_id: uuid.UUID) -> PipelineSummaryResponse:
    total_pipelines = db.query(Pipeline).filter(Pipeline.organization_id == organization_id).count()
    published_workflows = (
        db.query(Pipeline)
        .filter(Pipeline.organization_id == organization_id, Pipeline.workflow_status == "published")
        .count()
    )
    total_runs = db.query(PipelineExecution).filter(PipelineExecution.organization_id == organization_id).count()
    active_runs = (
        db.query(PipelineExecution)
        .filter(
            PipelineExecution.organization_id == organization_id,
            PipelineExecution.status.in_(["queued", "dispatching", "pending", "in_progress", "running"]),
        )
        .count()
    )
    successful_runs = (
        db.query(PipelineExecution)
        .filter(PipelineExecution.organization_id == organization_id, PipelineExecution.status == "success")
        .count()
    )
    failed_runs = (
        db.query(PipelineExecution)
        .filter(
            PipelineExecution.organization_id == organization_id,
            PipelineExecution.status.in_(["failure", "failed", "timed_out"]),
        )
        .count()
    )
    return PipelineSummaryResponse(
        total_pipelines=total_pipelines,
        published_workflows=published_workflows,
        total_runs=total_runs,
        active_runs=active_runs,
        successful_runs=successful_runs,
        failed_runs=failed_runs,
    )
