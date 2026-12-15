import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FinOpsBudgetCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    cost_center: str = Field(default="engineering", min_length=1, max_length=120)
    monthly_limit_usd: float = Field(gt=0)
    alert_threshold_pct: float = Field(default=80.0, ge=1.0, le=100.0)
    period: Literal["monthly", "quarterly", "annual"] = "monthly"


class FinOpsBudgetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    cost_center: str
    monthly_limit_usd: float
    alert_threshold_pct: float
    period: str
    created_at: datetime
    updated_at: datetime


class FinOpsCostRecordCreateRequest(BaseModel):
    environment_id: uuid.UUID | None = None
    provider: Literal["aws", "azure", "gcp", "local"] = "local"
    resource_name: str = Field(min_length=1, max_length=120)
    cost_center: str = Field(default="engineering", min_length=1, max_length=120)
    cost_usd: float = Field(ge=0.0)
    cost_type: Literal["estimated", "actual", "sample_import"] = "sample_import"
    cpu_utilization_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    memory_utilization_pct: float | None = Field(default=None, ge=0.0, le=100.0)


class FinOpsCostRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    environment_id: uuid.UUID | None
    provider: str
    resource_name: str
    cost_center: str
    cost_usd: float
    cost_type: str
    cpu_utilization_pct: float | None
    memory_utilization_pct: float | None
    recorded_at: datetime
