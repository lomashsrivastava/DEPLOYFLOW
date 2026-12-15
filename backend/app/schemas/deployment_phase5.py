import re
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

EnvType = Literal["development", "testing", "staging", "production", "custom"]
TargetType = Literal[
    "github_actions",
    "container_platform",
    "remote_agent",
    "kubernetes_adapter",
    "mock_sandbox",
]
RolloutStrategy = Literal["single", "sequential", "bounded_parallel"]
SECRET_KEY_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]{1,127}$")


class EnvironmentCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=64)
    env_type: EnvType = "development"
    url: str | None = Field(default=None, max_length=512)
    health_check_url: str | None = Field(default=None, max_length=512)
    requires_approval: bool | None = None
    allow_self_approval: bool = False
    max_concurrent_deployments: int = Field(default=1, ge=1, le=5)
    variables_json: dict[str, str] = Field(default_factory=dict)


class EnvironmentUpdateRequest(BaseModel):
    url: str | None = Field(default=None, max_length=512)
    health_check_url: str | None = Field(default=None, max_length=512)
    requires_approval: bool | None = None
    allow_self_approval: bool | None = None
    max_concurrent_deployments: int | None = Field(default=None, ge=1, le=5)
    variables_json: dict[str, str] | None = None


class EnvironmentResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    env_type: str
    url: str | None
    health_check_url: str | None
    requires_approval: bool
    allow_self_approval: bool
    is_archived: bool
    max_concurrent_deployments: int
    variables_json: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EnvironmentSecretUpsertRequest(BaseModel):
    key_name: str = Field(min_length=2, max_length=128)
    secret_value: str = Field(min_length=1, max_length=4096)

    @field_validator("key_name")
    @classmethod
    def validate_key_name(cls, v: str) -> str:
        val = v.strip().upper()
        if not SECRET_KEY_PATTERN.match(val):
            raise ValueError("Secret key_name must be UPPER_SNAKE_CASE (e.g. DATABASE_URL).")
        return val


class EnvironmentSecretMetaResponse(BaseModel):
    id: uuid.UUID
    environment_id: uuid.UUID
    key_name: str
    key_version: int
    masked_preview: str = "••••••••"
    updated_by: uuid.UUID | None
    updated_at: datetime


class TargetCreateRequest(BaseModel):
    environment_id: uuid.UUID
    name: str = Field(min_length=2, max_length=120)
    target_type: TargetType = "mock_sandbox"
    is_enabled: bool = True
    config_json: dict[str, Any] = Field(default_factory=dict)
    credentials: str | None = Field(default=None, max_length=4096)


class TargetUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    is_enabled: bool | None = None
    config_json: dict[str, Any] | None = None
    credentials: str | None = Field(default=None, max_length=4096)


class TargetResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    environment_id: uuid.UUID
    name: str
    target_type: str
    is_enabled: bool
    connection_status: str
    config_json: dict[str, Any] | None
    last_health_check_at: datetime | None
    last_deployed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DeploymentCreateRequest(BaseModel):
    environment_id: uuid.UUID
    image_id: uuid.UUID
    pipeline_id: uuid.UUID | None = None
    target_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    rollout_strategy: RolloutStrategy = "sequential"
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=128)
    approval_ttl_minutes: int = Field(default=120, ge=5, le=1440)
    execute_now: bool = True


class ApprovalDecisionRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=500)


class ApprovalResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    deployment_id: uuid.UUID
    reviewer_id: uuid.UUID
    decision: str
    comment: str | None
    expires_at: datetime | None
    decided_at: datetime

    model_config = {"from_attributes": True}


class DeploymentTargetExecutionResponse(BaseModel):
    id: uuid.UUID
    deployment_id: uuid.UUID
    target_id: uuid.UUID
    target_name: str
    target_type: str
    status: str
    execution_order: int
    logs: str | None
    error_summary: str | None
    started_at: datetime | None
    finished_at: datetime | None

    model_config = {"from_attributes": True}


class DeploymentResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    environment_id: uuid.UUID
    image_id: uuid.UUID
    pipeline_id: uuid.UUID | None
    target_type: str
    status: str
    image_digest: str | None
    canonical_image_ref: str | None
    approval_status: str
    approval_expires_at: datetime | None
    rollout_strategy: str
    idempotency_key: str | None
    approved_by: uuid.UUID | None
    deployed_by: uuid.UUID
    started_at: datetime | None
    finished_at: datetime | None
    failure_reason: str | None
    created_at: datetime
    updated_at: datetime
    target_executions: list[DeploymentTargetExecutionResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class DeploymentLogsResponse(BaseModel):
    deployment_id: uuid.UUID
    status: str
    logs: str
    target_logs: list[dict[str, Any]]
