import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, utcnow


class ContainerImage(Base):
    __tablename__ = "container_images"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_image_id_org"),
        UniqueConstraint("organization_id", "image_name", "digest", name="uq_image_org_name_digest"),
        CheckConstraint(
            "vulnerability_status IN ('pending', 'clean', 'warnings', 'critical')",
            name="ck_image_vuln_status",
        ),
        CheckConstraint(
            "build_status IN ('queued', 'building', 'pushing', 'verified', 'failed', 'cancelled')",
            name="ck_image_build_status",
        ),
        ForeignKeyConstraint(
            ["execution_id", "organization_id"],
            ["pipeline_executions.id", "pipeline_executions.organization_id"],
            ondelete="RESTRICT",
            name="fk_image_exec_org",
        ),
        ForeignKeyConstraint(
            ["repository_id", "organization_id"],
            ["repositories.id", "repositories.organization_id"],
            ondelete="RESTRICT",
            name="fk_image_repo_org",
        ),
        ForeignKeyConstraint(
            ["pipeline_id", "organization_id"],
            ["pipelines.id", "pipelines.organization_id"],
            ondelete="RESTRICT",
            name="fk_image_pipeline_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    execution_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    repository_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    pipeline_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    repository_name: Mapped[str] = mapped_column(String(255), nullable=False)
    image_name: Mapped[str] = mapped_column(String(255), nullable=False)
    tag: Mapped[str] = mapped_column(String(128), nullable=False)
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    digest: Mapped[str] = mapped_column(String(128), nullable=False)
    registry: Mapped[str] = mapped_column(String(255), default="ghcr.io", nullable=False)
    build_status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    dockerfile_path: Mapped[str] = mapped_column(String(255), default="Dockerfile", nullable=False)
    context_path: Mapped[str] = mapped_column(String(255), default=".", nullable=False)
    target_stage: Mapped[str | None] = mapped_column(String(128), nullable=True)
    platform: Mapped[str] = mapped_column(String(64), default="linux/amd64", nullable=False)
    additional_tags_json: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    local_image_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    canonical_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    digest_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    vulnerability_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    build_logs: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    sbom_format: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sbom_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    sbom_tool: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sbom_tool_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sbom_artifact_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sbom_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    triggered_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DeploymentEnvironment(Base, TimestampMixin):
    __tablename__ = "deployment_environments"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_env_id_org"),
        UniqueConstraint("organization_id", "name", name="uq_env_org_name"),
        CheckConstraint(
            "env_type IN ('development', 'testing', 'staging', 'production', 'custom')",
            name="ck_env_type",
        ),
        CheckConstraint(
            "max_concurrent_deployments >= 1 AND max_concurrent_deployments <= 5",
            name="ck_env_max_concurrent",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    env_type: Mapped[str] = mapped_column(String(32), default="development", nullable=False)
    url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_self_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    max_concurrent_deployments: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    config_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    variables_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    health_check_url: Mapped[str | None] = mapped_column(String(512), nullable=True)


class DeploymentTarget(Base, TimestampMixin):
    __tablename__ = "deployment_targets"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_target_id_org"),
        UniqueConstraint("environment_id", "name", name="uq_target_env_name"),
        CheckConstraint(
            "target_type IN ('github_actions', 'container_platform', 'remote_agent', 'kubernetes_adapter', 'mock_sandbox')",
            name="ck_target_type",
        ),
        CheckConstraint(
            "connection_status IN ('unknown', 'connected', 'invalid', 'disabled')",
            name="ck_target_conn_status",
        ),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="CASCADE",
            name="fk_target_env_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    target_type: Mapped[str] = mapped_column(String(32), default="mock_sandbox", nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    connection_status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    config_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    encrypted_credentials: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_health_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_deployed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EnvironmentSecret(Base, TimestampMixin):
    __tablename__ = "environment_secrets"
    __table_args__ = (
        UniqueConstraint("environment_id", "key_name", name="uq_env_secret_key"),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="CASCADE",
            name="fk_secret_env_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    environment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    key_name: Mapped[str] = mapped_column(String(128), nullable=False)
    encrypted_value: Mapped[str] = mapped_column(Text, nullable=False)
    key_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class Deployment(Base, TimestampMixin):
    __tablename__ = "deployments"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_deployment_id_org"),
        Index(
            "uq_deployment_org_idempotency",
            "organization_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        CheckConstraint(
            "target_type IN ('docker_compose', 'linux', 'kubernetes', 'helm', 'multi_target', 'mock_sandbox', 'github_actions', 'container_platform', 'remote_agent', 'kubernetes_adapter')",
            name="ck_deployment_target_type",
        ),
        CheckConstraint(
            "status IN ('queued', 'pending_approval', 'approved', 'running', 'deploying', 'succeeded', 'partially_succeeded', 'healthy', 'failed', 'cancelled', 'rolled_back')",
            name="ck_deployment_status",
        ),
        CheckConstraint(
            "approval_status IN ('not_required', 'pending_approval', 'approved', 'rejected', 'expired', 'cancelled')",
            name="ck_deployment_approval_status",
        ),
        CheckConstraint(
            "rollout_strategy IN ('single', 'sequential', 'bounded_parallel')",
            name="ck_deployment_rollout_strategy",
        ),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="RESTRICT",
            name="fk_deployment_env_org",
        ),
        ForeignKeyConstraint(
            ["image_id", "organization_id"],
            ["container_images.id", "container_images.organization_id"],
            ondelete="RESTRICT",
            name="fk_deployment_image_org",
        ),
        ForeignKeyConstraint(
            ["pipeline_id", "organization_id"],
            ["pipelines.id", "pipelines.organization_id"],
            ondelete="RESTRICT",
            name="fk_deployment_pipeline_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    image_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    pipeline_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    target_type: Mapped[str] = mapped_column(String(32), default="multi_target", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending_approval", nullable=False, index=True)
    image_digest: Mapped[str | None] = mapped_column(String(128), nullable=True)
    canonical_image_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    approval_status: Mapped[str] = mapped_column(String(32), default="not_required", nullable=False)
    approval_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rollout_strategy: Mapped[str] = mapped_column(String(32), default="sequential", nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    deployed_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    health_check_passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    deployment_logs: Mapped[str | None] = mapped_column(Text, nullable=True)


class DeploymentTargetExecution(Base, TimestampMixin):
    __tablename__ = "deployment_target_executions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')",
            name="ck_target_exec_status",
        ),
        ForeignKeyConstraint(
            ["deployment_id", "organization_id"],
            ["deployments.id", "deployments.organization_id"],
            ondelete="CASCADE",
            name="fk_target_exec_deployment_org",
        ),
        ForeignKeyConstraint(
            ["target_id", "organization_id"],
            ["deployment_targets.id", "deployment_targets.organization_id"],
            ondelete="RESTRICT",
            name="fk_target_exec_target_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    target_name: Mapped[str] = mapped_column(String(120), nullable=False)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    execution_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    logs: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DeploymentApproval(Base):
    __tablename__ = "deployment_approvals"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('approved', 'rejected', 'expired', 'cancelled')",
            name="ck_approval_decision",
        ),
        ForeignKeyConstraint(
            ["deployment_id", "organization_id"],
            ["deployments.id", "deployments.organization_id"],
            ondelete="RESTRICT",
            name="fk_approval_deployment_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    policy_snapshot_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Release(Base, TimestampMixin):
    __tablename__ = "releases"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_release_id_org"),
        UniqueConstraint("organization_id", "version_tag", name="uq_release_org_version"),
        CheckConstraint(
            "status IN ('draft', 'ready', 'promoted', 'rolled_back', 'archived')",
            name="ck_release_status",
        ),
        Index(
            "uq_releases_current_per_env",
            "environment_id",
            unique=True,
            postgresql_where=text("is_current = true"),
        ),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="RESTRICT",
            name="fk_release_env_org",
        ),
        ForeignKeyConstraint(
            ["deployment_id", "organization_id"],
            ["deployments.id", "deployments.organization_id"],
            ondelete="RESTRICT",
            name="fk_release_deployment_org",
        ),
        ForeignKeyConstraint(
            ["repository_id", "organization_id"],
            ["repositories.id", "repositories.organization_id"],
            ondelete="RESTRICT",
            name="fk_release_repo_org",
        ),
        ForeignKeyConstraint(
            ["pipeline_execution_id", "organization_id"],
            ["pipeline_executions.id", "pipeline_executions.organization_id"],
            ondelete="RESTRICT",
            name="fk_release_exec_org",
        ),
        ForeignKeyConstraint(
            ["image_id", "organization_id"],
            ["container_images.id", "container_images.organization_id"],
            ondelete="RESTRICT",
            name="fk_release_image_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    deployment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    repository_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    pipeline_execution_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    image_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    version_tag: Mapped[str] = mapped_column(String(128), nullable=False)
    image_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    canonical_image_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    release_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    sbom_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    promoted_from_release_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("releases.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class ReleasePromotion(Base):
    __tablename__ = "release_promotions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_approval', 'succeeded', 'failed', 'blocked')",
            name="ck_promotion_status",
        ),
        ForeignKeyConstraint(
            ["release_id", "organization_id"],
            ["releases.id", "releases.organization_id"],
            ondelete="RESTRICT",
            name="fk_promo_release_org",
        ),
        ForeignKeyConstraint(
            ["target_environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="RESTRICT",
            name="fk_promo_target_env_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    release_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    source_environment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    target_environment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    deployment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    image_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="succeeded", nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    promoted_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class HealthCheckConfig(Base, TimestampMixin):
    __tablename__ = "health_check_configs"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_hc_config_id_org"),
        CheckConstraint(
            "check_type IN ('http', 'https', 'tcp', 'container_readiness', 'adapter')",
            name="ck_hc_type",
        ),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="CASCADE",
            name="fk_hc_env_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    check_type: Mapped[str] = mapped_column(String(32), default="adapter", nullable=False)
    target_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    tcp_host: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tcp_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    retry_interval_seconds: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    failure_threshold: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    success_threshold: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    auto_rollback_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    stabilization_window_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class HealthCheckResult(Base):
    __tablename__ = "health_check_results"
    __table_args__ = (
        CheckConstraint("status IN ('healthy', 'unhealthy', 'unknown')", name="ck_hc_result_status"),
        ForeignKeyConstraint(
            ["config_id", "organization_id"],
            ["health_check_configs.id", "health_check_configs.organization_id"],
            ondelete="CASCADE",
            name="fk_hc_result_cfg_org",
        ),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="CASCADE",
            name="fk_hc_result_env_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    config_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    environment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    deployment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consecutive_successes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class RollbackRecord(Base):
    __tablename__ = "rollback_records"
    __table_args__ = (
        CheckConstraint("trigger_mode IN ('automatic', 'manual')", name="ck_rollback_trigger_mode"),
        CheckConstraint("status IN ('in_progress', 'succeeded', 'failed')", name="ck_rollback_status"),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="RESTRICT",
            name="fk_rollback_env_org",
        ),
        ForeignKeyConstraint(
            ["failed_deployment_id", "organization_id"],
            ["deployments.id", "deployments.organization_id"],
            ondelete="RESTRICT",
            name="fk_rollback_deployment_org",
        ),
        ForeignKeyConstraint(
            ["restored_release_id", "organization_id"],
            ["releases.id", "releases.organization_id"],
            ondelete="RESTRICT",
            name="fk_rollback_release_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    failed_deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    restored_release_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    restored_deployment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    trigger_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    policy_triggered: Mapped[str | None] = mapped_column(String(128), nullable=True)
    target_results_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="in_progress", nullable=False)
    executed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
