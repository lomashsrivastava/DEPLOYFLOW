import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class TerraformWorkspaceCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    environment_id: uuid.UUID | None = None
    backend_type: Literal["local", "s3", "gcs", "azurerm"] = "local"
    terraform_version: str = Field(default="1.9.8", min_length=3, max_length=32)


class TerraformWorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    environment_id: uuid.UUID | None
    name: str
    backend_type: str
    terraform_version: str
    workspace_path: str
    locking_supported: bool
    state_encrypted: bool
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class TerraformValidatePlanRequest(BaseModel):
    action: Literal["fmt", "validate", "plan", "destroy"] = "plan"
    hcl_content: str = Field(min_length=1, max_length=200000)
    destroy_confirmed: bool = False


class TerraformPlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    environment_id: uuid.UUID | None
    workspace_id: uuid.UUID | None
    workspace_name: str
    terraform_dir: str
    action: str
    status: str
    plan_output: str | None
    plan_hash: str | None
    resources_added: int
    resources_changed: int
    resources_destroyed: int
    policy_passed: bool
    policy_summary_json: dict[str, Any] | None
    destroy_confirmed: bool
    logs: str | None
    approved_by: uuid.UUID | None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class TerraformApproveRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=1000)


class TerraformStateMetaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    workspace_id: uuid.UUID
    plan_id: uuid.UUID | None
    serial: int
    state_hash: str
    created_by: uuid.UUID
    created_at: datetime


class TerraformDriftCheckRequest(BaseModel):
    simulate_drifted: bool = False
    resources_drifted: int = Field(default=0, ge=0, le=1000)


class TerraformDriftCheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    workspace_id: uuid.UUID
    drifted: bool
    resources_drifted: int
    drift_summary: str
    remediation_recommendation: str
    checked_by: uuid.UUID | None
    checked_at: datetime
