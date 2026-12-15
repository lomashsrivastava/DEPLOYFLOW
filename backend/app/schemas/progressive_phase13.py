import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ProgressiveCreateRequest(BaseModel):
    environment_id: uuid.UUID
    image_id: uuid.UUID
    release_id: uuid.UUID | None = None
    strategy: Literal["rolling", "blue_green", "canary"] = "canary"
    steps: list[int] | None = None
    approval_required: bool = False


class ProgressiveDeploymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    environment_id: uuid.UUID
    release_id: uuid.UUID | None
    image_id: uuid.UUID
    image_digest: str
    strategy: str
    steps_json: list[int]
    current_step_index: int
    traffic_percentage: int
    health_status: str
    promotion_status: str
    approval_required: bool
    execution_mode: str
    created_at: datetime
    updated_at: datetime


class ProgressiveHealthEvaluateRequest(BaseModel):
    availability_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    error_rate_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    latency_p95_ms: float | None = Field(default=None, ge=0.0, le=60000.0)
    min_availability_pct: float = Field(default=99.0, ge=0.0, le=100.0)
    max_error_rate_pct: float = Field(default=2.0, ge=0.0, le=100.0)
    max_latency_p95_ms: float = Field(default=500.0, ge=1.0, le=60000.0)


class ProgressiveHealthEvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    progressive_deployment_id: uuid.UUID
    step_index: int
    availability_pct: float | None
    error_rate_pct: float | None
    latency_p95_ms: float | None
    telemetry_present: bool
    evaluation_status: str
    reason: str
    evaluated_at: datetime


class ProgressivePromoteRequest(BaseModel):
    idempotency_key: str | None = Field(default=None, max_length=128)


class ProgressiveRollbackRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)
    idempotency_key: str | None = Field(default=None, max_length=128)
