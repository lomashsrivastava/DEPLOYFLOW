import uuid
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class GitHubConnectResponse(BaseModel):
    authorization_url: str
    state: str


class GitHubIntegrationResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    user_id: uuid.UUID
    github_user_id: int | None
    github_account_login: str
    avatar_url: str | None
    token_scopes: str | None
    status: str
    last_validated_at: datetime | None
    last_error: str | None
    expires_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RepositoryResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    integration_id: uuid.UUID | None
    github_repo_id: int
    owner_login: str | None
    name: str | None
    full_name: str
    html_url: str | None
    description: str | None
    language: str | None
    default_branch: str
    is_private: bool
    is_archived: bool
    is_active: bool
    pushed_at: datetime | None
    sync_status: str
    sync_error: str | None
    webhook_id: int | None
    webhook_status: str
    webhook_error: str | None
    last_delivery_at: datetime | None
    last_delivery_status: str | None
    last_synced_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RepositoryListResponse(BaseModel):
    items: list[RepositoryResponse]
    total: int
    page: int
    per_page: int


class RepositorySyncResult(BaseModel):
    synced_count: int
    created_count: int
    updated_count: int
    archived_count: int
    inaccessible_count: int
    errors: list[str]


class RepositoryUpdateRequest(BaseModel):
    default_branch: str | None = Field(default=None, min_length=1, max_length=120)
    is_active: bool | None = None


class WebhookStatusResponse(BaseModel):
    repository_id: uuid.UUID
    webhook_id: int | None
    webhook_status: str
    webhook_error: str | None
    last_delivery_at: datetime | None
    last_delivery_status: str | None
    callback_url_configured: bool
    manual_setup_instructions: str | None = None


class WebhookRegisterRequest(BaseModel):
    events: list[Literal["push", "pull_request", "create", "delete", "repository"]] = Field(
        default=["push", "pull_request", "create", "delete", "repository"]
    )
