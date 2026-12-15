import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class FindingInput(BaseModel):
    cve_id: str = Field(min_length=1, max_length=64)
    severity: Literal["critical", "high", "medium", "low", "info"] = "medium"
    package_name: str = Field(default="unknown", max_length=128)
    installed_version: str = Field(default="0.0.0", max_length=64)
    fixed_version: str | None = Field(default=None, max_length=64)
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)


class SecurityScanRunRequest(BaseModel):
    scanner: Literal["trivy", "gitleaks", "semgrep", "checkov", "cosign"] = "trivy"
    scan_type: Literal["image", "secrets", "sast", "iac", "dependencies", "signature"] = "image"
    image_id: uuid.UUID | None = None
    execution_id: uuid.UUID | None = None
    target_ref: str | None = Field(default=None, max_length=255)
    simulate_findings: list[FindingInput] | None = None


class SecurityScanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    execution_id: uuid.UUID | None
    image_id: uuid.UUID | None
    scanner: str
    scan_type: str
    status: str
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    findings_json: dict[str, Any] | None
    created_at: datetime


class VulnerabilityUpdateRequest(BaseModel):
    resolution_status: Literal["open", "fixed", "accepted_risk", "false_positive"]


class VulnerabilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    repository_id: uuid.UUID | None
    image_id: uuid.UUID | None
    image_digest: str
    cve_id: str
    package_name: str
    installed_version: str
    fixed_version: str | None
    severity: str
    scanner: str
    resolution_status: str
    first_detected_at: datetime
    last_detected_at: datetime


class SecurityPolicyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    block_critical_vulns: bool = True
    max_high_vulns: int = Field(default=5, ge=0, le=1000)
    require_sbom: bool = False
    require_verified_digest: bool = True
    require_signed_image: bool = False
    require_secret_scan: bool = True
    require_iac_scan: bool = False
    is_enabled: bool = True


class SecurityPolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    block_critical_vulns: bool
    max_high_vulns: int
    require_sbom: bool
    require_verified_digest: bool
    require_signed_image: bool
    require_secret_scan: bool
    require_iac_scan: bool
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class SecurityExceptionCreateRequest(BaseModel):
    policy_id: uuid.UUID
    scope_type: Literal["image", "repository", "release", "environment"] = "image"
    scope_id: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=3, max_length=2000)
    expires_in_days: int = Field(default=7, ge=1, le=90)


class SecurityExceptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    policy_id: uuid.UUID
    scope_type: str
    scope_id: str
    reason: str
    status: str
    requested_by: uuid.UUID
    approved_by: uuid.UUID | None
    expires_at: datetime
    created_at: datetime
    updated_at: datetime


class ImageSignRequest(BaseModel):
    signer_identity: str = Field(default="cosign-keyless-oidc", min_length=1, max_length=255)
    provenance_summary: str | None = Field(default=None, max_length=512)


class ImageSignatureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    image_id: uuid.UUID
    image_digest: str
    signer_identity: str
    tool: str
    verified: bool
    attestation_json: dict[str, Any] | None
    provenance_summary: str
    signed_at: datetime


class SecurityGateEvaluateRequest(BaseModel):
    environment_id: uuid.UUID | None = None
    image_id: uuid.UUID


class SecurityGateEvaluateResponse(BaseModel):
    passed: bool
    reasons: list[str]
    critical_count: int
    high_count: int
    open_secret_leaks: int
    image_signed: bool
    applied_exceptions: list[str]


class NotificationSendRequest(BaseModel):
    channel: Literal["email", "slack", "teams", "webhook"] = "slack"
    event_type: Literal[
        "deployment_success",
        "deployment_failure",
        "pipeline_failure",
        "rollback",
        "security_alert",
        "approval_required",
        "policy_violation",
    ] = "security_alert"
    recipient: str = Field(min_length=1, max_length=320)
    payload: dict[str, Any] | None = None
    dedup_key: str | None = Field(default=None, max_length=128)


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    channel: str
    event_type: str
    recipient: str
    payload_json: dict[str, Any] | None
    status: str
    error_message: str | None
    created_at: datetime


class NotificationPreferenceUpsertRequest(BaseModel):
    channel: Literal["email", "slack", "teams"]
    min_severity: Literal["info", "warning", "critical"] = "warning"
    cooldown_seconds: int = Field(default=300, ge=0, le=86400)
    is_enabled: bool = True


class NotificationPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    channel: str
    min_severity: str
    cooldown_seconds: int
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class SecurityDashboardResponse(BaseModel):
    total_scans: int
    passed_scans: int
    failed_scans: int
    open_critical: int
    open_high: int
    open_medium: int
    open_low: int
    signed_images: int
    active_policies: int
    active_exceptions: int
    recent_notifications: int
