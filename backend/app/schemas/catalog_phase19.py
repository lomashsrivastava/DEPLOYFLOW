import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ServiceCatalogCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")
    description: str | None = Field(default=None, max_length=2000)
    repository_id: uuid.UUID | None = None
    team_owner: str = Field(min_length=1, max_length=120)
    technical_owner: str = Field(min_length=1, max_length=120)
    lifecycle_status: Literal["experimental", "production", "deprecated"] = "experimental"
    language: str = Field(min_length=1, max_length=64)
    framework: str = Field(min_length=1, max_length=64)
    criticality: Literal["tier1", "tier2", "tier3"] = "tier2"
    runbook_url: str | None = Field(default=None, max_length=512)
    docs_available: bool = False
    metadata_json: dict[str, Any] | None = None


class ServiceCatalogUpdateRequest(BaseModel):
    description: str | None = Field(default=None, max_length=2000)
    repository_id: uuid.UUID | None = None
    team_owner: str | None = Field(default=None, min_length=1, max_length=120)
    technical_owner: str | None = Field(default=None, min_length=1, max_length=120)
    lifecycle_status: Literal["experimental", "production", "deprecated"] | None = None
    criticality: Literal["tier1", "tier2", "tier3"] | None = None
    runbook_url: str | None = Field(default=None, max_length=512)
    docs_available: bool | None = None
    metadata_json: dict[str, Any] | None = None


class ServiceCatalogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID | None
    name: str
    description: str | None
    team_owner: str
    technical_owner: str
    lifecycle_status: str
    language: str
    framework: str
    criticality: str
    runbook_url: str | None
    docs_available: bool
    metadata_json: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class ServiceDependencyCreateRequest(BaseModel):
    service_id: uuid.UUID
    depends_on_service_id: uuid.UUID
    dependency_type: Literal["runtime", "build", "data"] = "runtime"


class ServiceDependencyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    service_id: uuid.UUID
    depends_on_service_id: uuid.UUID
    dependency_type: str
    created_at: datetime


class GoldenPathTemplateInfo(BaseModel):
    template_id: str
    name: str
    version: str
    language: str
    framework: str
    description: str


class GoldenPathGenerateRequest(BaseModel):
    template_id: Literal["fastapi-service", "react-vite-app", "python-worker"]
    service_name: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9-]*$")
    team_owner: str = Field(min_length=1, max_length=120)
    technical_owner: str = Field(min_length=1, max_length=120)
    create_github_repo: bool = False


class GoldenPathGenerateResponse(BaseModel):
    service: ServiceCatalogResponse
    template_id: str
    template_version: str
    generated_files: list[str]
    output_directory: str
    github_repo_status: str
    secrets_embedded: bool
