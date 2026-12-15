import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ReleaseCreateRequest(BaseModel):
    repository_id: uuid.UUID
    image_id: uuid.UUID
    environment_id: uuid.UUID | None = None
    pipeline_execution_id: uuid.UUID | None = None
    deployment_id: uuid.UUID | None = None
    version_tag: str = Field(min_length=1, max_length=128)
    release_notes: str | None = Field(default=None, max_length=10000)


class ReleaseUpdateRequest(BaseModel):
    release_notes: str | None = Field(default=None, max_length=10000)


class ReleasePromoteRequest(BaseModel):
    target_environment_id: uuid.UUID
    target_ids: list[uuid.UUID] | None = None
    comment: str | None = Field(default=None, max_length=2000)


class ReleaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    environment_id: uuid.UUID | None
    deployment_id: uuid.UUID | None
    repository_id: uuid.UUID | None
    pipeline_execution_id: uuid.UUID | None
    image_id: uuid.UUID | None
    version_tag: str
    image_digest: str
    canonical_image_ref: str | None
    commit_sha: str | None
    release_notes: str | None
    status: str
    sbom_verified: bool
    is_current: bool
    promoted_from_release_id: uuid.UUID | None
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class ReleasePromotionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    release_id: uuid.UUID
    source_environment_id: uuid.UUID | None
    target_environment_id: uuid.UUID
    deployment_id: uuid.UUID | None
    image_digest: str
    status: str
    comment: str | None
    promoted_by: uuid.UUID
    approved_by: uuid.UUID | None
    created_at: datetime


class HealthCheckConfigCreateRequest(BaseModel):
    environment_id: uuid.UUID
    name: str = Field(min_length=1, max_length=120)
    check_type: Literal["http", "https", "tcp", "readiness", "adapter"] = "adapter"
    target_url: str | None = Field(default=None, max_length=512)
    tcp_host: str | None = Field(default=None, max_length=255)
    tcp_port: int | None = Field(default=None, ge=1, le=65535)
    timeout_seconds: int = Field(default=5, ge=1, le=60)
    retry_interval_seconds: int = Field(default=10, ge=1, le=300)
    failure_threshold: int = Field(default=3, ge=1, le=20)
    success_threshold: int = Field(default=2, ge=1, le=20)
    auto_rollback_enabled: bool = False
    stabilization_window_seconds: int = Field(default=60, ge=0, le=3600)


class HealthCheckConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    environment_id: uuid.UUID
    name: str
    check_type: str
    target_url: str | None
    tcp_host: str | None
    tcp_port: int | None
    timeout_seconds: int
    retry_interval_seconds: int
    failure_threshold: int
    success_threshold: int
    auto_rollback_enabled: bool
    stabilization_window_seconds: int
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class HealthCheckExecuteRequest(BaseModel):
    deployment_id: uuid.UUID | None = None
    simulate_status: Literal["healthy", "unhealthy"] | None = None
    latency_ms: int | None = Field(default=25, ge=0, le=60000)


class HealthCheckResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    config_id: uuid.UUID
    environment_id: uuid.UUID
    deployment_id: uuid.UUID | None
    status: str
    status_code: int | None
    latency_ms: int | None
    consecutive_failures: int
    consecutive_successes: int
    error_summary: str | None
    checked_at: datetime


class RollbackCreateRequest(BaseModel):
    environment_id: uuid.UUID
    failed_deployment_id: uuid.UUID
    restored_release_id: uuid.UUID | None = None
    reason: str = Field(min_length=3, max_length=2000)


class RollbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    environment_id: uuid.UUID
    failed_deployment_id: uuid.UUID
    restored_release_id: uuid.UUID
    restored_deployment_id: uuid.UUID | None
    trigger_mode: str
    reason: str
    policy_triggered: str | None
    target_results_json: list[dict[str, Any]] | None
    status: str
    executed_by: uuid.UUID | None
    created_at: datetime
    completed_at: datetime | None
