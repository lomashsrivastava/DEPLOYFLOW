import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ClusterCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider: Literal["eks", "gke", "aks", "kind", "generic"] = "generic"
    api_server_url: str = Field(min_length=8, max_length=512)
    auth_mode: Literal["oidc", "token", "kubeconfig"] = "token"
    credentials: str = Field(min_length=1, max_length=8192)
    environment_id: uuid.UUID | None = None
    allowed_namespaces: list[str] | None = None


class ClusterUpdateRequest(BaseModel):
    is_enabled: bool | None = None
    environment_id: uuid.UUID | None = None
    allowed_namespaces: list[str] | None = None


class ClusterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    environment_id: uuid.UUID | None
    name: str
    provider: str
    api_server_url: str
    auth_mode: str
    is_enabled: bool
    connection_status: str
    allowed_namespaces_json: list[str] | None
    last_health_check_at: datetime | None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class ManifestValidateRequest(BaseModel):
    manifest_yaml: str = Field(min_length=1, max_length=200000)
    allowed_namespaces: list[str] | None = None


class HelmReleaseCreateRequest(BaseModel):
    cluster_id: uuid.UUID
    environment_id: uuid.UUID | None = None
    release_name: str = Field(min_length=1, max_length=120)
    chart_name: str = Field(min_length=1, max_length=255)
    chart_version: str = Field(min_length=1, max_length=64)
    chart_source: str = Field(min_length=1, max_length=512)
    namespace: str = Field(default="default", min_length=1, max_length=64)
    values_json: dict[str, Any] | None = None
    image_id: uuid.UUID


class HelmReleaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    cluster_id: uuid.UUID
    environment_id: uuid.UUID | None
    release_name: str
    chart_name: str
    chart_version: str
    chart_source: str
    namespace: str
    values_json: dict[str, Any] | None
    image_digest: str
    status: str
    revision: int
    logs: str | None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class MultiClusterDeployRequest(BaseModel):
    cluster_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)
    image_id: uuid.UUID
    environment_id: uuid.UUID | None = None
    namespace: str = Field(default="default", min_length=1, max_length=64)
    workload_kind: str = Field(default="Deployment", min_length=1, max_length=32)
    workload_name: str = Field(min_length=1, max_length=120)
    replicas: int = Field(default=2, ge=1, le=100)
    rollout_strategy: Literal["sequential", "bounded_parallel"] = "sequential"


class KubernetesDeploymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    cluster_id: uuid.UUID
    environment_id: uuid.UUID | None
    deployment_id: uuid.UUID | None
    namespace: str
    workload_kind: str
    workload_name: str
    image_digest: str
    canonical_image_ref: str
    replicas_desired: int
    replicas_ready: int
    status: str
    health_status: str
    logs: str | None
    error_summary: str | None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
