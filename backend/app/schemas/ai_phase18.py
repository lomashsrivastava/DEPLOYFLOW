import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PipelineFailureAnalyzeRequest(BaseModel):
    log_text: str = Field(min_length=1, max_length=50000)
    execution_id: uuid.UUID | None = None


class DeploymentRiskAssessRequest(BaseModel):
    environment_id: uuid.UUID
    image_id: uuid.UUID | None = None
    changed_files_count: int | None = Field(default=None, ge=0)


class IncidentSummaryRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    deployment_id: uuid.UUID | None = None
    symptoms: str = Field(min_length=1, max_length=10000)


class AIAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    analysis_type: str
    provider: str
    execution_mode: str
    category: str | None
    risk_score: float | None
    confidence_pct: float
    summary: str
    evidence_json: dict[str, Any]
    created_at: datetime
