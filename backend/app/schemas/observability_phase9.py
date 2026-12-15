import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["debug", "info", "warn", "error"]
AlertSeverity = Literal["info", "warning", "critical"]
AlertChannel = Literal["email", "slack", "teams"]
SLIType = Literal["availability", "deployment_success_rate", "pipeline_reliability", "build_latency"]


class LogIngestRequest(BaseModel):
    service_name: str = Field(min_length=2, max_length=64)
    severity: Severity = "info"
    message: str = Field(min_length=1, max_length=4000)
    correlation_id: str | None = None
    trace_id: str | None = None
    execution_id: uuid.UUID | None = None
    deployment_id: uuid.UUID | None = None


class LogResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    correlation_id: str
    trace_id: str | None
    span_id: str | None
    service_name: str
    severity: str
    message: str
    execution_id: uuid.UUID | None
    deployment_id: uuid.UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertRuleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    event_type: str = Field(min_length=2, max_length=64)
    severity: AlertSeverity = "warning"
    channel: AlertChannel = "slack"
    destination: str = Field(min_length=3, max_length=320)


class AlertRuleResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    event_type: str
    severity: str
    channel: str
    destination: str
    is_enabled: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertFireRequest(BaseModel):
    rule_id: uuid.UUID | None = None
    event_type: str = Field(min_length=2, max_length=64)
    severity: AlertSeverity = "warning"
    title: str = Field(min_length=2, max_length=200)
    summary: str = Field(min_length=2, max_length=2000)
    dedup_key: str = Field(min_length=2, max_length=128)


class AlertEventResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    rule_id: uuid.UUID | None
    event_type: str
    severity: str
    title: str
    summary: str
    dedup_key: str
    status: str
    acknowledged_by: uuid.UUID | None
    resolved_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SLOCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    service_name: str = Field(min_length=2, max_length=64)
    sli_type: SLIType = "deployment_success_rate"
    target_percentage: float = Field(default=99.5, ge=50.0, le=99.999)
    window_days: int = Field(default=30, ge=1, le=90)
    good_events: int = Field(default=100, ge=0)
    total_events: int = Field(default=100, ge=0)


class SLOResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    service_name: str
    sli_type: str
    target_percentage: float
    window_days: int
    good_events: int
    total_events: int
    error_budget_remaining: float
    breached: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
