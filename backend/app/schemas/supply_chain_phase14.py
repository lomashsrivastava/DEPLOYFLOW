import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ProvenanceGenerateRequest(BaseModel):
    builder_identity: str = Field(default="deployflow-buildx-worker", min_length=1, max_length=255)


class ProvenanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    image_id: uuid.UUID
    image_digest: str
    source_repository: str
    source_commit_sha: str
    pipeline_execution_id: uuid.UUID | None
    builder_identity: str
    provenance_format: str
    slsa_level_claimed: str
    verification_status: str
    sbom_ref: str | None
    scan_refs_json: list[str] | None
    provenance_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ArtifactTrustEvaluateRequest(BaseModel):
    environment_id: uuid.UUID | None = None
    expected_signer: str | None = Field(default=None, max_length=255)
    require_provenance: bool = True
    require_sbom: bool = False
    enforcement_mode: Literal["audit", "warn", "block"] = "block"


class ArtifactTrustDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    image_id: uuid.UUID
    image_digest: str
    enforcement_mode: str
    decision: str
    reasons_json: list[str]
    evaluated_at: datetime
