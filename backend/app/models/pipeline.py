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


class Pipeline(Base, TimestampMixin):
    __tablename__ = "pipelines"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_pipeline_id_org"),
        CheckConstraint(
            "pipeline_type IN ('ci', 'cd_ready', 'ci_cd_ready', 'custom')",
            name="ck_pipeline_type",
        ),
        CheckConstraint(
            "workflow_status IN ('draft', 'published', 'out_of_sync', 'error')",
            name="ck_pipeline_workflow_status",
        ),
        CheckConstraint(
            "deployment_target IN ('docker_compose', 'linux', 'kubernetes', 'helm')",
            name="ck_pipeline_deploy_target",
        ),
        ForeignKeyConstraint(
            ["repository_id", "organization_id"],
            ["repositories.id", "repositories.organization_id"],
            ondelete="CASCADE",
            name="fk_pipeline_repo_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    target_environment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    pipeline_type: Mapped[str] = mapped_column(String(32), default="ci", nullable=False)
    branch: Mapped[str] = mapped_column(String(120), default="main", nullable=False)
    build_command: Mapped[str | None] = mapped_column(Text, nullable=True)
    test_command: Mapped[str | None] = mapped_column(Text, nullable=True)
    dockerfile_path: Mapped[str] = mapped_column(String(255), default="Dockerfile", nullable=False)
    registry_target: Mapped[str | None] = mapped_column(String(255), nullable=True)
    security_scan_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    deployment_target: Mapped[str] = mapped_column(String(32), default="docker_compose", nullable=False)
    config_yaml: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    workflow_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    workflow_status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    workflow_commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    workflow_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    github_workflow_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class PipelineStage(Base, TimestampMixin):
    __tablename__ = "pipeline_stages"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_stage_id_org"),
        UniqueConstraint("pipeline_id", "stage_order", name="uq_stage_pipeline_order"),
        ForeignKeyConstraint(
            ["pipeline_id", "organization_id"],
            ["pipelines.id", "pipelines.organization_id"],
            ondelete="CASCADE",
            name="fk_stage_pipeline_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    pipeline_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    stage_order: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    command: Mapped[str | None] = mapped_column(Text, nullable=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=600, nullable=False)
    continue_on_error: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class PipelineExecution(Base, TimestampMixin):
    __tablename__ = "pipeline_executions"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_execution_id_org"),
        Index("ix_exec_pipeline_started", "pipeline_id", "started_at"),
        Index(
            "uq_exec_org_github_run_attempt",
            "organization_id",
            "github_run_id",
            "github_run_attempt",
            unique=True,
            postgresql_where=text("github_run_id IS NOT NULL"),
        ),
        CheckConstraint(
            "trigger_type IN ('manual', 'workflow_dispatch', 'webhook_push', 'webhook_pr', 'retry')",
            name="ck_exec_trigger_type",
        ),
        CheckConstraint(
            "status IN ('queued', 'dispatching', 'pending', 'in_progress', 'running', 'success', 'failure', 'failed', 'cancelled', 'timed_out', 'action_required', 'unknown')",
            name="ck_exec_status",
        ),
        ForeignKeyConstraint(
            ["pipeline_id", "organization_id"],
            ["pipelines.id", "pipelines.organization_id"],
            ondelete="CASCADE",
            name="fk_exec_pipeline_org",
        ),
        ForeignKeyConstraint(
            ["repository_id", "organization_id"],
            ["repositories.id", "repositories.organization_id"],
            ondelete="RESTRICT",
            name="fk_exec_repo_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    pipeline_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    repository_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    trigger_type: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    commit_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    branch: Mapped[str] = mapped_column(String(120), nullable=False)
    github_workflow_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    github_run_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    github_run_attempt: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    workflow_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    triggered_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)


class PipelineStageExecution(Base):
    __tablename__ = "pipeline_stage_executions"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_stage_exec_id_org"),
        CheckConstraint(
            "status IN ('queued', 'pending', 'in_progress', 'running', 'success', 'failure', 'failed', 'skipped', 'cancelled', 'timed_out', 'unknown')",
            name="ck_stage_exec_status",
        ),
        ForeignKeyConstraint(
            ["execution_id", "organization_id"],
            ["pipeline_executions.id", "pipeline_executions.organization_id"],
            ondelete="CASCADE",
            name="fk_stage_exec_execution_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    execution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    stage_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    stage_name: Mapped[str] = mapped_column(String(120), nullable=False)
    stage_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    github_job_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    job_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    runner_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    conclusion: Mapped[str | None] = mapped_column(String(32), nullable=True)
    exit_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    html_url: Mapped[str | None] = mapped_column(String(512), nullable=True)


class PipelineJobLog(Base):
    __tablename__ = "pipeline_job_logs"
    __table_args__ = (
        CheckConstraint("log_level IN ('info', 'warn', 'error', 'debug')", name="ck_job_log_level"),
        ForeignKeyConstraint(
            ["execution_id", "organization_id"],
            ["pipeline_executions.id", "pipeline_executions.organization_id"],
            ondelete="CASCADE",
            name="fk_job_log_exec_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    execution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    stage_name: Mapped[str] = mapped_column(String(120), nullable=False)
    log_level: Mapped[str] = mapped_column(String(16), default="info", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
