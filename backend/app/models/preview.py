import uuid
from datetime import datetime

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
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class PreviewEnvironment(Base, TimestampMixin):
    __tablename__ = "preview_environments"
    __table_args__ = (
        UniqueConstraint("organization_id", "repository_id", "pr_number", name="uq_prev_org_repo_pr"),
        CheckConstraint(
            "status IN ('pending', 'provisioning', 'building', 'deploying', 'ready', 'failed', 'expired', 'cleaning', 'cleaned', 'cleanup_failed')",
            name="ck_prev_status",
        ),
        CheckConstraint("cleanup_status IN ('none', 'pending', 'cleaned', 'failed')", name="ck_prev_cleanup_status"),
        CheckConstraint("adapter_type IN ('mock_sandbox', 'kubernetes', 'docker_local')", name="ck_prev_adapter"),
        CheckConstraint("execution_mode IN ('real', 'simulated')", name="ck_prev_exec_mode"),
        ForeignKeyConstraint(
            ["repository_id", "organization_id"],
            ["repositories.id", "repositories.organization_id"],
            ondelete="CASCADE",
            name="fk_prev_repo_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    pr_number: Mapped[int] = mapped_column(Integer, nullable=False)
    branch: Mapped[str] = mapped_column(String(120), nullable=False)
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    is_fork_pr: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    secrets_isolated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    image_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    image_digest: Mapped[str | None] = mapped_column(String(128), nullable=True)
    adapter_type: Mapped[str] = mapped_column(String(32), default="mock_sandbox", nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(16), default="simulated", nullable=False)
    preview_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    cleanup_status: Mapped[str] = mapped_column(String(32), default="none", nullable=False)
    ttl_minutes: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cleaned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
