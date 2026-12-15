import uuid

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_role
from app.database.session import get_db
from app.middleware.rate_limit import enforce_auth_rate_limit
from app.schemas.pipeline import (
    PipelineCreateRequest,
    PipelineExecutionResponse,
    PipelineJobResponse,
    PipelineResponse,
    PipelineRunCreateRequest,
    PipelineSummaryResponse,
    PipelineUpdateRequest,
    PipelineValidateRequest,
    PipelineValidationResponse,
)
from app.services import pipeline_execution_service, pipeline_service

router = APIRouter(tags=["pipelines"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/pipelines", response_model=list[PipelineResponse])
def list_pipelines(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[PipelineResponse]:
    items = pipeline_service.list_pipelines(db, organization_id=ctx.organization.id)
    return [PipelineResponse.model_validate(p) for p in items]


@router.post("/pipelines", response_model=PipelineResponse, status_code=status.HTTP_201_CREATED)
def create_pipeline(
    payload: PipelineCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> PipelineResponse:
    pipeline = pipeline_service.create_pipeline(
        db,
        organization_id=ctx.organization.id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return PipelineResponse.model_validate(pipeline)


@router.post("/pipelines/validate", response_model=PipelineValidationResponse)
def validate_pipeline_config(
    payload: PipelineValidateRequest,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> PipelineValidationResponse:
    return pipeline_service.validate_pipeline_payload(
        db,
        organization_id=ctx.organization.id,
        config=payload.config,
        config_yaml=payload.config_yaml,
    )


@router.get("/pipelines/{pipeline_id}", response_model=PipelineResponse)
def get_pipeline(
    pipeline_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> PipelineResponse:
    p = pipeline_service.get_pipeline(db, organization_id=ctx.organization.id, pipeline_id=pipeline_id)
    return PipelineResponse.model_validate(p)


@router.patch("/pipelines/{pipeline_id}", response_model=PipelineResponse)
def update_pipeline(
    pipeline_id: uuid.UUID,
    payload: PipelineUpdateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> PipelineResponse:
    p = pipeline_service.update_pipeline(
        db,
        organization_id=ctx.organization.id,
        pipeline_id=pipeline_id,
        payload=payload,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return PipelineResponse.model_validate(p)


@router.delete("/pipelines/{pipeline_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pipeline(
    pipeline_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> None:
    pipeline_service.delete_pipeline(
        db,
        organization_id=ctx.organization.id,
        pipeline_id=pipeline_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )


@router.post("/pipelines/{pipeline_id}/validate", response_model=PipelineValidationResponse)
def validate_saved_pipeline(
    pipeline_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> PipelineValidationResponse:
    p = pipeline_service.get_pipeline(db, organization_id=ctx.organization.id, pipeline_id=pipeline_id)
    return pipeline_service.validate_pipeline_payload(
        db,
        organization_id=ctx.organization.id,
        config=None,
        config_yaml=p.config_yaml,
        pipeline_id=str(p.id),
    )


@router.get("/pipelines/{pipeline_id}/yaml-preview")
def preview_pipeline_yaml(
    pipeline_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> Response:
    yaml_text = pipeline_service.get_yaml_preview(
        db, organization_id=ctx.organization.id, pipeline_id=pipeline_id
    )
    return Response(content=yaml_text, media_type="text/plain")


@router.post(
    "/pipelines/{pipeline_id}/publish-workflow",
    response_model=PipelineResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def publish_workflow(
    pipeline_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> PipelineResponse:
    p = pipeline_service.publish_pipeline_workflow(
        db,
        organization_id=ctx.organization.id,
        pipeline_id=pipeline_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return PipelineResponse.model_validate(p)


@router.post(
    "/pipelines/{pipeline_id}/runs",
    response_model=PipelineExecutionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def dispatch_run(
    pipeline_id: uuid.UUID,
    request: Request,
    payload: PipelineRunCreateRequest | None = None,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> PipelineExecutionResponse:
    run = pipeline_execution_service.dispatch_pipeline_run(
        db,
        organization_id=ctx.organization.id,
        pipeline_id=pipeline_id,
        branch=payload.branch if payload else None,
        inputs=payload.inputs if payload else {},
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return PipelineExecutionResponse.model_validate(run)


@router.get("/pipelines/{pipeline_id}/runs", response_model=list[PipelineExecutionResponse])
def list_runs(
    pipeline_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[PipelineExecutionResponse]:
    runs = pipeline_execution_service.list_pipeline_runs(
        db, organization_id=ctx.organization.id, pipeline_id=pipeline_id
    )
    return [PipelineExecutionResponse.model_validate(r) for r in runs]


@router.get("/pipeline-runs/{run_id}", response_model=PipelineExecutionResponse)
def get_run(
    run_id: uuid.UUID,
    sync: bool = False,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> PipelineExecutionResponse:
    if sync:
        run = pipeline_execution_service.sync_execution_status(
            db, organization_id=ctx.organization.id, run_id=run_id
        )
    else:
        run = pipeline_execution_service.get_execution(
            db, organization_id=ctx.organization.id, run_id=run_id
        )
    return PipelineExecutionResponse.model_validate(run)


@router.post("/pipeline-runs/{run_id}/cancel", response_model=PipelineExecutionResponse)
def cancel_run(
    run_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> PipelineExecutionResponse:
    run = pipeline_execution_service.cancel_execution(
        db,
        organization_id=ctx.organization.id,
        run_id=run_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return PipelineExecutionResponse.model_validate(run)


@router.post("/pipeline-runs/{run_id}/rerun", response_model=PipelineExecutionResponse)
def rerun_run(
    run_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("developer")),
    db: Session = Depends(get_db),
) -> PipelineExecutionResponse:
    run = pipeline_execution_service.rerun_execution(
        db,
        organization_id=ctx.organization.id,
        run_id=run_id,
        actor=ctx.user,
        ip_address=_client_ip(request),
    )
    return PipelineExecutionResponse.model_validate(run)


@router.get("/pipeline-runs/{run_id}/jobs", response_model=list[PipelineJobResponse])
def list_run_jobs(
    run_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[PipelineJobResponse]:
    jobs = pipeline_execution_service.list_execution_jobs(
        db, organization_id=ctx.organization.id, run_id=run_id
    )
    return [PipelineJobResponse.model_validate(j) for j in jobs]


@router.get("/pipeline-jobs/{job_id}/logs")
def get_job_logs(
    job_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return pipeline_execution_service.get_job_logs_redacted(
        db, organization_id=ctx.organization.id, job_record_id=job_id
    )


@router.get("/dashboard/pipeline-summary", response_model=PipelineSummaryResponse)
def pipeline_dashboard_summary(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> PipelineSummaryResponse:
    return pipeline_service.get_pipeline_summary(db, organization_id=ctx.organization.id)
