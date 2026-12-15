import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PreviewCreateRequest(BaseModel):
    repository_id: uuid.UUID
    pr_number: int = Field(ge=1, le=10000000)
    branch: str = Field(min_length=1, max_length=120)
    commit_sha: str = Field(min_length=40, max_length=40, pattern=r"^[0-9a-fA-F]{40}$")
    is_fork_pr: bool = False
    image_id: uuid.UUID | None = None
    adapter_type: Literal["mock_sandbox", "kubernetes", "docker_local"] = "mock_sandbox"
    ttl_minutes: int = Field(default=120, ge=5, le=1440)


class PreviewWebhookEventRequest(BaseModel):
    repository_id: uuid.UUID
    action: Literal["opened", "reopened", "synchronize", "closed"]
    pr_number: int = Field(ge=1, le=10000000)
    branch: str = Field(min_length=1, max_length=120)
    commit_sha: str = Field(min_length=40, max_length=40, pattern=r"^[0-9a-fA-F]{40}$")
    is_fork_pr: bool = False


class PreviewEnvironmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID
    pr_number: int
    branch: str
    commit_sha: str
    is_fork_pr: bool
    secrets_isolated: bool
    image_id: uuid.UUID | None
    image_digest: str | None
    adapter_type: str
    execution_mode: str
    preview_url: str | None
    status: str
    cleanup_status: str
    ttl_minutes: int
    expires_at: datetime
    cleaned_at: datetime | None
    error_summary: str | None
    created_at: datetime
    updated_at: datetime
