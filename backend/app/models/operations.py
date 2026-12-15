import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, utcnow


class SecurityScan(Base):
    __tablename__ = "security_scans"
    __table_args__ = (
        CheckConstraint(
            "scanner IN ('gitleaks', 'trivy', 'sonarqube', 'checkov', 'semgrep', 'cosign')",
            name="ck_scan_scanner",
        ),
        CheckConstraint(
            "scan_type IN ('secrets', 'dependencies', 'image', 'iac', 'code_quality', 'sast', 'signature')",
            name="ck_scan_type",
        ),
        CheckConstraint("status IN ('passed', 'failed', 'error')", name="ck_scan_status"),
        ForeignKeyConstraint(
            ["execution_id", "organization_id"],
            ["pipeline_executions.id", "pipeline_executions.organization_id"],
            ondelete="CASCADE",
            name="fk_scan_exec_org",
        ),
        ForeignKeyConstraint(
            ["image_id", "organization_id"],
            ["container_images.id", "container_images.organization_id"],
            ondelete="RESTRICT",
            name="fk_scan_image_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    execution_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    image_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    scanner: Mapped[str] = mapped_column(String(32), nullable=False)
    scan_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    critical_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    high_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    medium_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    low_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    findings_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TerraformWorkspace(TimestampMixin, Base):
    __tablename__ = "terraform_workspaces"
    __table_args__ = (
        CheckConstraint("backend_type IN ('local', 's3', 'gcs', 'azurerm')", name="ck_tf_ws_backend_type"),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            name="fk_tf_ws_env_org",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "organization_id", name="uq_tf_ws_id_org"),
        UniqueConstraint("organization_id", "name", name="uq_tf_ws_org_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    backend_type: Mapped[str] = mapped_column(String(32), nullable=False, default="local")
    terraform_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.9.8")
    workspace_path: Mapped[str] = mapped_column(String(512), nullable=False)
    locking_supported: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    state_encrypted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class InfrastructurePlan(TimestampMixin, Base):
    __tablename__ = "infrastructure_plans"
    __table_args__ = (
        CheckConstraint("action IN ('fmt', 'validate', 'plan', 'apply', 'destroy')", name="ck_infra_action"),
        CheckConstraint(
            "status IN ('pending_approval', 'approved', 'succeeded', 'failed')",
            name="ck_infra_status",
        ),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="RESTRICT",
            name="fk_infra_env_org",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "organization_id"],
            ["terraform_workspaces.id", "terraform_workspaces.organization_id"],
            ondelete="CASCADE",
            name="fk_infra_ws_org",
        ),
        UniqueConstraint("id", "organization_id", name="uq_infra_plan_id_org"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    workspace_name: Mapped[str] = mapped_column(String(120), nullable=False)
    terraform_dir: Mapped[str] = mapped_column(String(255), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending_approval", nullable=False)
    plan_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    plan_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resources_added: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resources_changed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resources_destroyed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    policy_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    policy_summary_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    destroy_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    logs: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class TerraformStateRecord(Base):
    __tablename__ = "terraform_state_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["plan_id", "organization_id"],
            ["infrastructure_plans.id", "infrastructure_plans.organization_id"],
            name="fk_tf_state_plan_org",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "organization_id"],
            ["terraform_workspaces.id", "terraform_workspaces.organization_id"],
            name="fk_tf_state_ws_org",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    plan_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    serial: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    encrypted_state_blob: Mapped[str] = mapped_column(Text, nullable=False)
    state_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TerraformDriftCheck(Base):
    __tablename__ = "terraform_drift_checks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "organization_id"],
            ["terraform_workspaces.id", "terraform_workspaces.organization_id"],
            name="fk_tf_drift_ws_org",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    drifted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    resources_drifted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    drift_summary: Mapped[str] = mapped_column(Text, nullable=False)
    remediation_recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    checked_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("channel IN ('email', 'slack', 'teams', 'webhook')", name="ck_notif_channel"),
        CheckConstraint(
            "event_type IN ('deployment_success', 'deployment_failure', 'pipeline_failure', 'rollback', 'security_alert', 'approval_required', 'policy_violation')",
            name="ck_notif_event_type",
        ),
        CheckConstraint("status IN ('pending', 'sent', 'failed', 'deduplicated')", name="ck_notif_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    recipient: Mapped[str] = mapped_column(String(320), nullable=False)
    payload_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
