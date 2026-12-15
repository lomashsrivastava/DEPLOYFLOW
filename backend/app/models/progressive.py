import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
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


class ProgressiveDeployment(Base, TimestampMixin):
    __tablename__ = "progressive_deployments"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_prog_dep_id_org"),
        CheckConstraint("strategy IN ('rolling', 'blue_green', 'canary')", name="ck_prog_strategy"),
        CheckConstraint("health_status IN ('healthy', 'unhealthy', 'unknown')", name="ck_prog_health"),
        CheckConstraint(
            "promotion_status IN ('in_progress', 'paused', 'pending_approval', 'promoted', 'rolled_back', 'failed')",
            name="ck_prog_promo_status",
        ),
        CheckConstraint("execution_mode IN ('real', 'simulated')", name="ck_prog_exec_mode"),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="RESTRICT",
            name="fk_prog_env_org",
        ),
        ForeignKeyConstraint(
            ["image_id", "organization_id"],
            ["container_images.id", "container_images.organization_id"],
            ondelete="RESTRICT",
            name="fk_prog_img_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    release_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    image_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    image_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    strategy: Mapped[str] = mapped_column(String(32), nullable=False)
    steps_json: Mapped[list[int]] = mapped_column(JSONB, nullable=False)
    current_step_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    traffic_percentage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    health_status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    promotion_status: Mapped[str] = mapped_column(String(32), default="in_progress", nullable=False)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(16), default="simulated", nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class ProgressiveDeploymentStep(Base):
    __tablename__ = "progressive_deployment_steps"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'active', 'completed', 'failed', 'rolled_back')", name="ck_prog_step_st"),
        ForeignKeyConstraint(
            ["progressive_deployment_id", "organization_id"],
            ["progressive_deployments.id", "progressive_deployments.organization_id"],
            ondelete="CASCADE",
            name="fk_prog_step_dep_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    progressive_deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    step_index: Mapped[int] = mapped_column(Integer, nullable=False)
    target_percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    observation_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)


class TrafficAllocation(Base):
    __tablename__ = "traffic_allocations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["progressive_deployment_id", "organization_id"],
            ["progressive_deployments.id", "progressive_deployments.organization_id"],
            ondelete="CASCADE",
            name="fk_prog_traf_dep_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    progressive_deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    stable_percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    candidate_percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    slot: Mapped[str] = mapped_column(String(32), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ProgressiveHealthEvaluation(Base):
    __tablename__ = "progressive_health_evaluations"
    __table_args__ = (
        CheckConstraint("evaluation_status IN ('passed', 'failed', 'unknown')", name="ck_prog_eval_st"),
        ForeignKeyConstraint(
            ["progressive_deployment_id", "organization_id"],
            ["progressive_deployments.id", "progressive_deployments.organization_id"],
            ondelete="CASCADE",
            name="fk_prog_eval_dep_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    progressive_deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    step_index: Mapped[int] = mapped_column(Integer, nullable=False)
    availability_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_rate_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    latency_p95_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    telemetry_present: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evaluation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ProgressivePromotion(Base):
    __tablename__ = "progressive_promotions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["progressive_deployment_id", "organization_id"],
            ["progressive_deployments.id", "progressive_deployments.organization_id"],
            ondelete="CASCADE",
            name="fk_prog_promo_dep_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    progressive_deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    from_percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    to_percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    promoted_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ProgressiveRollbackEvent(Base):
    __tablename__ = "progressive_rollback_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["progressive_deployment_id", "organization_id"],
            ["progressive_deployments.id", "progressive_deployments.organization_id"],
            ondelete="CASCADE",
            name="fk_prog_rb_dep_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    progressive_deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    triggered_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="succeeded", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
