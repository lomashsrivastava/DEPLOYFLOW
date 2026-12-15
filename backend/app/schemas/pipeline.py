import re
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ALLOWED_RUNNERS = {"ubuntu-latest", "ubuntu-22.04", "ubuntu-24.04"}

PINNED_ACTIONS: dict[str, str] = {
    "actions/checkout@v4": "actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683",
    "actions/setup-python@v5": "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065",
    "actions/setup-node@v4": "actions/setup-node@49933ea5288caeca864211e84af83f7d68ce5048",
    "actions/cache@v4": "actions/cache@5a3ec84eff668545956fd18022155c47e93e2684",
    "actions/upload-artifact@v4": "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",
}

ALLOWED_ACTION_PREFIXES = set(PINNED_ACTIONS.keys()) | set(PINNED_ACTIONS.values())
SECRET_REF_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
SAFE_ID_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}$")


class PipelineStepConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=120)
    uses: str | None = Field(default=None, max_length=200)
    run: str | None = Field(default=None, max_length=2000)
    with_params: dict[str, str | int | bool] | None = Field(default=None, alias="with")
    env: dict[str, str] | None = None

    @model_validator(mode="after")
    def validate_step_source(self) -> "PipelineStepConfig":
        if bool(self.uses) == bool(self.run):
            raise ValueError("Each step must specify exactly one of 'uses' or 'run'.")
        if self.uses and self.uses not in ALLOWED_ACTION_PREFIXES:
            raise ValueError(
                f"Action '{self.uses}' is not in the approved actions allowlist: {sorted(PINNED_ACTIONS.keys())}"
            )
        return self


class PipelineJobConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=63)
    runner: str = Field(default="ubuntu-latest")
    timeout_minutes: int = Field(default=15, ge=1, le=60)
    env: dict[str, str] = Field(default_factory=dict)
    secret_refs: list[str] = Field(default_factory=list)
    steps: list[PipelineStepConfig] = Field(min_length=1, max_length=25)

    @field_validator("name")
    @classmethod
    def validate_job_name(cls, v: str) -> str:
        if not SAFE_ID_PATTERN.match(v):
            raise ValueError("Job name must match ^[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}$.")
        return v

    @field_validator("runner")
    @classmethod
    def validate_runner(cls, v: str) -> str:
        if v not in ALLOWED_RUNNERS:
            raise ValueError(f"Runner '{v}' is not allowed. Allowed: {sorted(ALLOWED_RUNNERS)}")
        return v

    @field_validator("secret_refs")
    @classmethod
    def validate_secret_refs(cls, refs: list[str]) -> list[str]:
        for ref in refs:
            if not SECRET_REF_PATTERN.match(ref):
                raise ValueError(f"Invalid secret reference '{ref}'. Must be UPPER_SNAKE_CASE.")
        return refs


class PipelineStageConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=63)
    needs: list[str] = Field(default_factory=list)
    jobs: list[PipelineJobConfig] = Field(min_length=1, max_length=10)

    @field_validator("name")
    @classmethod
    def validate_stage_name(cls, v: str) -> str:
        if not SAFE_ID_PATTERN.match(v):
            raise ValueError("Stage name must match ^[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}$.")
        return v


class BranchTriggerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    branches: list[str] = Field(min_length=1, max_length=10)


class PipelineTriggersConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    push: BranchTriggerConfig | None = None
    pull_request: BranchTriggerConfig | None = None
    manual: bool = True

    @model_validator(mode="after")
    def ensure_at_least_one_trigger(self) -> "PipelineTriggersConfig":
        if not self.push and not self.pull_request and not self.manual:
            raise ValueError("At least one trigger (push, pull_request, or manual) must be enabled.")
        return self


class PipelineRepositoryRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=64)
    branch: str = Field(default="main", min_length=1, max_length=120)


class PipelineConfigDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Literal["1"] = "1"
    name: str = Field(min_length=2, max_length=120)
    pipeline_type: Literal["ci", "cd_ready", "ci_cd_ready", "custom"] = "ci"
    repository: PipelineRepositoryRef
    triggers: PipelineTriggersConfig = Field(default_factory=PipelineTriggersConfig)
    retry_attempts: int = Field(default=0, ge=0, le=3)
    stages: list[PipelineStageConfig] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def validate_stage_dag(self) -> "PipelineConfigDocument":
        stage_names = [s.name for s in self.stages]
        if len(stage_names) != len(set(stage_names)):
            raise ValueError("Duplicate stage names are not permitted.")

        total_jobs = sum(len(s.jobs) for s in self.stages)
        if total_jobs > 20:
            raise ValueError("Total jobs across all stages cannot exceed 20.")

        name_set = set(stage_names)
        adj: dict[str, list[str]] = {}
        for stage in self.stages:
            for dep in stage.needs:
                if dep not in name_set:
                    raise ValueError(f"Stage '{stage.name}' depends on unknown stage '{dep}'.")
                if dep == stage.name:
                    raise ValueError(f"Stage '{stage.name}' cannot depend on itself.")
            adj[stage.name] = stage.needs

        visiting: set[str] = set()
        visited: set[str] = set()

        def dfs(node: str) -> None:
            if node in visited:
                return
            if node in visiting:
                raise ValueError(f"Cyclic dependency detected involving stage '{node}'.")
            visiting.add(node)
            for dep in adj[node]:
                dfs(dep)
            visiting.remove(node)
            visited.add(node)

        for name in stage_names:
            dfs(name)
        return self


class PipelineCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    repository_id: uuid.UUID
    pipeline_type: Literal["ci", "cd_ready", "ci_cd_ready", "custom"] = "ci"
    branch: str = Field(default="main", min_length=1, max_length=120)
    config: PipelineConfigDocument | None = None
    config_yaml: str | None = None


class PipelineUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    branch: str | None = Field(default=None, min_length=1, max_length=120)
    is_active: bool | None = None
    config: PipelineConfigDocument | None = None
    config_yaml: str | None = None


class PipelineValidateRequest(BaseModel):
    config: PipelineConfigDocument | None = None
    config_yaml: str | None = None


class PipelineResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID
    name: str
    pipeline_type: str
    branch: str
    config_yaml: str | None
    config_json: dict[str, Any] | None
    workflow_path: str | None
    workflow_status: str
    workflow_commit_sha: str | None
    workflow_version: int
    github_workflow_id: int | None
    is_active: bool
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PipelineValidationResponse(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)
    generated_workflow_yaml: str | None = None


class PipelineRunCreateRequest(BaseModel):
    branch: str | None = Field(default=None, min_length=1, max_length=120)
    inputs: dict[str, str] = Field(default_factory=dict)


class PipelineExecutionResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    pipeline_id: uuid.UUID
    repository_id: uuid.UUID | None
    trigger_type: str
    commit_sha: str | None
    commit_message: str | None
    branch: str
    github_workflow_id: int | None
    github_run_id: int | None
    github_run_attempt: int
    workflow_url: str | None
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    duration_seconds: int | None
    triggered_by: uuid.UUID | None
    error_summary: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PipelineJobResponse(BaseModel):
    id: uuid.UUID
    execution_id: uuid.UUID
    github_job_id: int | None
    stage_order: int
    stage_name: str
    job_name: str | None
    runner_name: str | None
    status: str
    conclusion: str | None
    html_url: str | None
    started_at: datetime | None
    finished_at: datetime | None

    model_config = {"from_attributes": True}


class PipelineSummaryResponse(BaseModel):
    total_pipelines: int
    published_workflows: int
    total_runs: int
    active_runs: int
    successful_runs: int
    failed_runs: int
