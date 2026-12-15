import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel


class AuditEventResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    ip_address: str | None
    metadata_json: dict[str, Any] | None
    created_at: datetime

    model_config = {"from_attributes": True}


class DashboardSummaryResponse(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    member_count: int
    repository_count: int
    pipeline_count: int
    execution_count: int
    environment_count: int
    deployment_count: int
    recent_audit_events: list[AuditEventResponse]
