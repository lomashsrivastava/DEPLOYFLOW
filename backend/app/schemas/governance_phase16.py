import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class GovernancePolicyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    enforcement_mode: Literal["audit", "warn", "block"] = "block"
    rego_source: str = Field(default="package deployflow.policy\ndefault allow = true", min_length=5, max_length=50000)
    rules_json: dict[str, Any] = Field(
        default_factory=lambda: {
            "prohibit_privileged": True,
            "require_digest_pinning": True,
            "require_sbom_prod": False,
            "require_provenance": False,
            "require_resource_limits": True,
            "approved_registries": ["ghcr.io"],
        }
    )


class GovernancePolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    version: int
    enforcement_mode: str
    adapter_mode: str
    rego_source: str
    rules_json: dict[str, Any]
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class GovernanceEvaluateRequest(BaseModel):
    policy_id: uuid.UUID
    resource_type: str = Field(default="deployment", max_length=64)
    resource_id: str = Field(min_length=1, max_length=128)
    context: dict[str, Any] = Field(default_factory=dict)


class GovernanceDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    policy_id: uuid.UUID
    resource_type: str
    resource_id: str
    enforcement_mode: str
    decision: str
    adapter_mode: str
    violations_json: list[str]
    evaluated_at: datetime


class VaultSecretRefCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    vault_path: str = Field(min_length=1, max_length=255)
    kv_version: int = Field(default=2, ge=1, le=2)
    auth_method: str = Field(default="approle", max_length=32)
    lease_seconds: int = Field(default=3600, ge=60, le=86400)


class VaultSecretRefResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    vault_path: str
    kv_version: int
    secret_version: int
    auth_method: str
    lease_seconds: int
    status: str
    last_accessed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class OIDCProviderCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    issuer_url: str = Field(min_length=8, max_length=512)
    client_id: str = Field(min_length=1, max_length=255)
    audience: str = Field(min_length=1, max_length=255)
    discovery_url: str = Field(min_length=8, max_length=512)
    default_role: Literal["viewer", "developer", "admin"] = "viewer"
    allow_owner_mapping: bool = False


class OIDCProviderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    issuer_url: str
    client_id: str
    audience: str
    discovery_url: str
    default_role: str
    allow_owner_mapping: bool
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class OIDCAuthStartResponse(BaseModel):
    state: str
    nonce: str
    code_challenge: str
    authorization_url: str


class OIDCCallbackVerifyRequest(BaseModel):
    state: str
    nonce: str
    issuer: str
    audience: str
    subject: str
    requested_role: Literal["viewer", "developer", "admin", "owner"] = "viewer"
    code: str | None = None
    code_verifier: str | None = None
    id_token: str | None = None
    jwks_json: dict[str, Any] | None = None
