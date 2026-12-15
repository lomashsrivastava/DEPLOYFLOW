import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, get_current_user, require_org_role
from app.database.session import get_db
from app.models.deployment import Deployment, DeploymentEnvironment
from app.models.github import Repository
from app.models.identity import AuditEvent, OrganizationMember, User
from app.models.pipeline import Pipeline, PipelineExecution
from app.schemas.dashboard import AuditEventResponse, DashboardSummaryResponse
from app.schemas.organization import (
    MemberAddRequest,
    MemberRoleUpdateRequest,
    OrganizationCreate,
    OrganizationMemberResponse,
    OrganizationResponse,
)
from app.services import organization_service

router = APIRouter(prefix="/organizations", tags=["organizations"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("", response_model=list[OrganizationResponse])
def list_organizations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrganizationResponse]:
    rows = organization_service.list_user_organizations(db, user_id=current_user.id)
    return [
        OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            owner_id=org.owner_id,
            created_at=org.created_at,
            role=role,
        )
        for org, role in rows
    ]


@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    org, role = organization_service.create_organization(
        db,
        name=payload.name,
        slug=payload.slug,
        owner=current_user,
        ip_address=_client_ip(request),
    )
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        owner_id=org.owner_id,
        created_at=org.created_at,
        role=role,
    )


@router.get("/{org_id}", response_model=OrganizationResponse)
def get_organization(
    ctx: OrgContext = Depends(require_org_role("viewer")),
) -> OrganizationResponse:
    org = ctx.organization
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        owner_id=org.owner_id,
        created_at=org.created_at,
        role=ctx.role,
    )


@router.get("/{org_id}/members", response_model=list[OrganizationMemberResponse])
def list_organization_members(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[OrganizationMemberResponse]:
    rows = organization_service.list_members(db, organization_id=ctx.organization.id)
    return [
        OrganizationMemberResponse(
            id=member.id,
            organization_id=member.organization_id,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=member.role,
            created_at=member.created_at,
        )
        for member, user in rows
    ]


@router.post(
    "/{org_id}/members",
    response_model=OrganizationMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_organization_member(
    payload: MemberAddRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> OrganizationMemberResponse:
    member, user = organization_service.add_member(
        db,
        organization_id=ctx.organization.id,
        email=payload.email,
        role=payload.role,
        actor=ctx.user,
        actor_role=ctx.role,
        ip_address=_client_ip(request),
    )
    return OrganizationMemberResponse(
        id=member.id,
        organization_id=member.organization_id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=member.role,
        created_at=member.created_at,
    )


@router.patch("/{org_id}/members/{member_id}", response_model=OrganizationMemberResponse)
def update_organization_member_role(
    member_id: uuid.UUID,
    payload: MemberRoleUpdateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> OrganizationMemberResponse:
    member, user = organization_service.update_member_role(
        db,
        organization_id=ctx.organization.id,
        member_id=member_id,
        new_role=payload.role,
        actor=ctx.user,
        actor_role=ctx.role,
        ip_address=_client_ip(request),
    )
    return OrganizationMemberResponse(
        id=member.id,
        organization_id=member.organization_id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=member.role,
        created_at=member.created_at,
    )


@router.delete("/{org_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_organization_member(
    member_id: uuid.UUID,
    request: Request,
    ctx: OrgContext = Depends(require_org_role("admin")),
    db: Session = Depends(get_db),
) -> None:
    organization_service.remove_member(
        db,
        organization_id=ctx.organization.id,
        member_id=member_id,
        actor=ctx.user,
        actor_role=ctx.role,
        ip_address=_client_ip(request),
    )


@router.get("/{org_id}/dashboard", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    org_id = ctx.organization.id
    member_count = db.query(OrganizationMember).filter(OrganizationMember.organization_id == org_id).count()
    repository_count = db.query(Repository).filter(Repository.organization_id == org_id).count()
    pipeline_count = db.query(Pipeline).filter(Pipeline.organization_id == org_id).count()
    execution_count = db.query(PipelineExecution).filter(PipelineExecution.organization_id == org_id).count()
    environment_count = db.query(DeploymentEnvironment).filter(DeploymentEnvironment.organization_id == org_id).count()
    deployment_count = db.query(Deployment).filter(Deployment.organization_id == org_id).count()

    recent_events = (
        db.query(AuditEvent)
        .filter(AuditEvent.organization_id == org_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(10)
        .all()
    )

    return DashboardSummaryResponse(
        organization_id=org_id,
        organization_name=ctx.organization.name,
        member_count=member_count,
        repository_count=repository_count,
        pipeline_count=pipeline_count,
        execution_count=execution_count,
        environment_count=environment_count,
        deployment_count=deployment_count,
        recent_audit_events=[AuditEventResponse.model_validate(e) for e in recent_events],
    )


@router.get("/{org_id}/audit-events", response_model=list[AuditEventResponse])
def list_audit_events(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: OrgContext = Depends(require_org_role("viewer")),
    db: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    events = (
        db.query(AuditEvent)
        .filter(AuditEvent.organization_id == ctx.organization.id)
        .order_by(AuditEvent.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [AuditEventResponse.model_validate(e) for e in events]
