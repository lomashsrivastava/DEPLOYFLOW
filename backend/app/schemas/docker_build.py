import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

PlatformType = Literal["linux/amd64", "linux/arm64"]
SbomFormatType = Literal["spdx-json", "cyclonedx-json"]


class BuildCreateRequest(BaseModel):
    repository_id: uuid.UUID
    commit_sha: str = Field(min_length=40, max_length=40)
    image_name: str = Field(min_length=2, max_length=255)
    dockerfile_path: str = Field(default="Dockerfile", max_length=255)
    context_path: str = Field(default=".", max_length=255)
    target_stage: str | None = Field(default=None, max_length=128)
    platform: PlatformType = "linux/amd64"
    build_args: dict[str, str] = Field(default_factory=dict)
    additional_tags: list[str] = Field(default_factory=list)
    sbom_format: SbomFormatType = "spdx-json"
    pipeline_id: uuid.UUID | None = None
    execution_id: uuid.UUID | None = None

    @field_validator("build_args")
    @classmethod
    def validate_build_args_no_secrets(cls, v: dict[str, str]) -> dict[str, str]:
        blocked = ("SECRET", "TOKEN", "PASSWORD", "PRIVATE_KEY", "API_KEY")
        for key in v:
            upper = key.upper()
            if any(b in upper for b in blocked):
                raise ValueError(f"Secret-like build_arg '{key}' is not permitted.")
        return v


class DockerfileValidateRequest(BaseModel):
    dockerfile_content: str = Field(min_length=1, max_length=100000)
    target_stage: str | None = None


class DockerfileValidateResponse(BaseModel):
    valid: bool
    errors: list[str]
    warnings: list[str]
    stages: list[str]


class BuildConfigRequest(BaseModel):
    dockerfile_path: str = Field(default="Dockerfile", max_length=255)
    context_path: str = Field(default=".", max_length=255)
    platform: PlatformType = "linux/amd64"


class ContainerImageResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID
    image_name: str
    tag: str
    commit_sha: str
    digest: str
    registry: str
    build_status: str
    dockerfile_path: str
    context_path: str
    target_stage: str | None
    platform: str
    additional_tags_json: list[str] | None
    canonical_ref: str | None
    digest_verified: bool
    size_bytes: int | None
    vulnerability_status: str
    error_summary: str | None
    sbom_format: str | None
    sbom_tool: str | None
    sbom_tool_version: str | None
    sbom_generated_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class GhcrStatusResponse(BaseModel):
    registry: str = "ghcr.io"
    configured: bool
    authenticated: bool
    account_login: str | None = None
    message: str
