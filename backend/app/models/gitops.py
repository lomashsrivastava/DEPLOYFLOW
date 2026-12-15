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


class GitOpsRepositorySource(Base, TimestampMixin):
    __tablename__ = "gitops_repository_sources"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_gitops_src_id_org"),
        ForeignKeyConstraint(
            ["repository_id", "organization_id"],
            ["repositories.id", "repositories.organization_id"],
            ondelete="RESTRICT",
            name="fk_gitops_src_repo_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    branch: Mapped[str] = mapped_column(String(120), default="main", nullable=False)
    path: Mapped[str] = mapped_column(String(255), default="deploy/", nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class GitOpsPolicy(Base, TimestampMixin):
    __tablename__ = "gitops_policies"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_gitops_pol_id_org"),
        UniqueConstraint("organization_id", "name", name="uq_gitops_pol_org_name"),
        CheckConstraint(
            "reconciliation_mode IN ('manual', 'automatic', 'report_only')",
            name="ck_gitops_pol_mode",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    reconciliation_mode: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)
    require_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    block_on_security_gate: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class GitOpsEnvironmentBinding(Base, TimestampMixin):
    __tablename__ = "gitops_environment_bindings"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_gitops_bind_id_org"),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="RESTRICT",
            name="fk_gitops_bind_env_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    cluster_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    namespace: Mapped[str] = mapped_column(String(64), default="default", nullable=False)


class GitOpsApplication(Base, TimestampMixin):
    __tablename__ = "gitops_applications"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_gitops_app_id_org"),
        UniqueConstraint("organization_id", "name", name="uq_gitops_app_org_name"),
        CheckConstraint("sync_status IN ('synced', 'out_of_sync', 'syncing', 'error')", name="ck_gitops_app_sync"),
        CheckConstraint("drift_status IN ('clean', 'drifted', 'unknown')", name="ck_gitops_app_drift"),
        ForeignKeyConstraint(
            ["source_id", "organization_id"],
            ["gitops_repository_sources.id", "gitops_repository_sources.organization_id"],
            ondelete="RESTRICT",
            name="fk_gitops_app_src_org",
        ),
        ForeignKeyConstraint(
            ["binding_id", "organization_id"],
            ["gitops_environment_bindings.id", "gitops_environment_bindings.organization_id"],
            ondelete="RESTRICT",
            name="fk_gitops_app_bind_org",
        ),
        ForeignKeyConstraint(
            ["policy_id", "organization_id"],
            ["gitops_policies.id", "gitops_policies.organization_id"],
            ondelete="RESTRICT",
            name="fk_gitops_app_pol_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    binding_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    policy_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    desired_revision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    observed_revision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    desired_image_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    desired_image_digest: Mapped[str | None] = mapped_column(String(128), nullable=True)
    desired_replicas: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sync_status: Mapped[str] = mapped_column(String(32), default="out_of_sync", nullable=False)
    drift_status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class GitOpsSync(Base):
    __tablename__ = "gitops_syncs"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'syncing', 'succeeded', 'failed', 'cancelled')", name="ck_gitops_sync_st"),
        CheckConstraint("trigger_type IN ('manual', 'webhook', 'poll')", name="ck_gitops_sync_trig"),
        ForeignKeyConstraint(
            ["application_id", "organization_id"],
            ["gitops_applications.id", "gitops_applications.organization_id"],
            ondelete="CASCADE",
            name="fk_gitops_sync_app_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="succeeded", nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class GitOpsResourceState(Base, TimestampMixin):
    __tablename__ = "gitops_resource_states"
    __table_args__ = (
        ForeignKeyConstraint(
            ["application_id", "organization_id"],
            ["gitops_applications.id", "gitops_applications.organization_id"],
            ondelete="CASCADE",
            name="fk_gitops_res_app_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    resource_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_name: Mapped[str] = mapped_column(String(120), nullable=False)
    namespace: Mapped[str] = mapped_column(String(64), default="default", nullable=False)
    desired_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    observed_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    image_digest: Mapped[str | None] = mapped_column(String(128), nullable=True)
    replicas_desired: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    replicas_observed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class GitOpsDriftRecord(Base):
    __tablename__ = "gitops_drift_records"
    __table_args__ = (
        CheckConstraint(
            "drift_type IN ('missing', 'modified', 'unexpected', 'image_digest', 'replicas', 'config')",
            name="ck_gitops_drift_type",
        ),
        CheckConstraint("severity IN ('low', 'medium', 'high', 'critical')", name="ck_gitops_drift_sev"),
        CheckConstraint("resolution_status IN ('open', 'reconciled', 'ignored')", name="ck_gitops_drift_res"),
        ForeignKeyConstraint(
            ["application_id", "organization_id"],
            ["gitops_applications.id", "gitops_applications.organization_id"],
            ondelete="CASCADE",
            name="fk_gitops_drift_app_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    resource_identity: Mapped[str] = mapped_column(String(255), nullable=False)
    drift_type: Mapped[str] = mapped_column(String(32), nullable=False)
    desired_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    observed_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    difference_summary: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class GitOpsReconciliation(Base, TimestampMixin):
    __tablename__ = "gitops_reconciliations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('preview', 'pending_approval', 'approved', 'running', 'succeeded', 'failed', 'cancelled', 'blocked')",
            name="ck_gitops_rec_st",
        ),
        CheckConstraint("execution_mode IN ('real', 'simulated')", name="ck_gitops_rec_mode"),
        ForeignKeyConstraint(
            ["application_id", "organization_id"],
            ["gitops_applications.id", "gitops_applications.organization_id"],
            ondelete="CASCADE",
            name="fk_gitops_rec_app_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    policy_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    preview_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="preview", nullable=False)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    execution_mode: Mapped[str] = mapped_column(String(16), default="simulated", nullable=False)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
