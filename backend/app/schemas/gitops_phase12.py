import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class GitOpsPolicyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    reconciliation_mode: Literal["manual", "automatic", "report_only"] = "manual"
    require_approval: bool = True
    block_on_security_gate: bool = True


class GitOpsPolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    reconciliation_mode: str
    require_approval: bool
    block_on_security_gate: bool
    created_at: datetime
    updated_at: datetime


class GitOpsApplicationCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    repository_id: uuid.UUID
    branch: str = Field(default="main", min_length=1, max_length=120)
    path: str = Field(default="deploy/", min_length=1, max_length=255)
    environment_id: uuid.UUID
    cluster_id: uuid.UUID | None = None
    namespace: str = Field(default="default", min_length=1, max_length=64)
    policy_id: uuid.UUID
    desired_image_id: uuid.UUID | None = None
    desired_replicas: int = Field(default=2, ge=1, le=100)


class GitOpsApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    source_id: uuid.UUID
    binding_id: uuid.UUID
    policy_id: uuid.UUID
    desired_revision: str | None
    observed_revision: str | None
    desired_image_id: uuid.UUID | None
    desired_image_digest: str | None
    desired_replicas: int
    sync_status: str
    drift_status: str
    last_synced_at: datetime | None
    created_at: datetime
    updated_at: datetime


class GitOpsSyncRequest(BaseModel):
    commit_sha: str = Field(min_length=40, max_length=40, pattern=r"^[0-9a-fA-F]{40}$")
    trigger_type: Literal["manual", "webhook", "poll"] = "manual"
    desired_manifest_yaml: str = Field(min_length=1, max_length=200000)
    observed_resources: list[dict[str, Any]] | None = None
    idempotency_key: str | None = Field(default=None, max_length=128)


class GitOpsSyncResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    application_id: uuid.UUID
    commit_sha: str
    status: str
    trigger_type: str
    idempotency_key: str | None
    summary: str | None
    created_at: datetime


class GitOpsDriftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    application_id: uuid.UUID
    resource_identity: str
    drift_type: str
    desired_value: str | None
    observed_value: str | None
    difference_summary: str
    severity: str
    resolution_status: str
    detected_at: datetime


class GitOpsReconcileRequest(BaseModel):
    preview_only: bool = False
    approve: bool = False
    idempotency_key: str | None = Field(default=None, max_length=128)


class GitOpsReconciliationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    application_id: uuid.UUID
    policy_mode: str
    preview_json: dict[str, Any] | None
    status: str
    approved_by: uuid.UUID | None
    idempotency_key: str | None
    execution_mode: str
    error_summary: str | None
    created_at: datetime
    updated_at: datetime
