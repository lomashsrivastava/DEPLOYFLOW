import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, utcnow


class FinOpsBudget(Base, TimestampMixin):
    __tablename__ = "finops_budgets"
    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_finops_budget_org_name"),
        CheckConstraint("period IN ('monthly', 'quarterly', 'annual')", name="ck_finops_budget_period"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    cost_center: Mapped[str] = mapped_column(String(120), default="engineering", nullable=False)
    monthly_limit_usd: Mapped[float] = mapped_column(Float, nullable=False)
    alert_threshold_pct: Mapped[float] = mapped_column(Float, default=80.0, nullable=False)
    period: Mapped[str] = mapped_column(String(16), default="monthly", nullable=False)


class FinOpsCostRecord(Base):
    __tablename__ = "finops_cost_records"
    __table_args__ = (
        CheckConstraint("provider IN ('aws', 'azure', 'gcp', 'local')", name="ck_finops_provider"),
        CheckConstraint("cost_type IN ('estimated', 'actual', 'sample_import')", name="ck_finops_cost_type"),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            ondelete="SET NULL",
            name="fk_finops_cost_env_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    provider: Mapped[str] = mapped_column(String(16), default="local", nullable=False)
    resource_name: Mapped[str] = mapped_column(String(120), nullable=False)
    cost_center: Mapped[str] = mapped_column(String(120), default="engineering", nullable=False)
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    cost_type: Mapped[str] = mapped_column(String(24), default="estimated", nullable=False)
    cpu_utilization_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    memory_utilization_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
