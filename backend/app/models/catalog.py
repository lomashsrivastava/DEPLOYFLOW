import uuid
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, ForeignKeyConstraint, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class ServiceCatalogEntry(Base, TimestampMixin):
    __tablename__ = "service_catalog_entries"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_svc_cat_id_org"),
        UniqueConstraint("organization_id", "name", name="uq_svc_cat_org_name"),
        CheckConstraint("criticality IN ('tier1', 'tier2', 'tier3')", name="ck_svc_criticality"),
        CheckConstraint("lifecycle_status IN ('experimental', 'production', 'deprecated')", name="ck_svc_lifecycle"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    team_owner: Mapped[str] = mapped_column(String(120), nullable=False)
    technical_owner: Mapped[str] = mapped_column(String(120), nullable=False)
    lifecycle_status: Mapped[str] = mapped_column(String(32), default="experimental", nullable=False)
    language: Mapped[str] = mapped_column(String(64), nullable=False)
    framework: Mapped[str] = mapped_column(String(64), nullable=False)
    criticality: Mapped[str] = mapped_column(String(16), default="tier2", nullable=False)
    runbook_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    docs_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)


class ServiceDependency(Base, TimestampMixin):
    __tablename__ = "service_dependencies"
    __table_args__ = (
        UniqueConstraint("organization_id", "service_id", "depends_on_service_id", name="uq_svc_dep_pair"),
        CheckConstraint("dependency_type IN ('runtime', 'build', 'data')", name="ck_svc_dep_type"),
        ForeignKeyConstraint(
            ["service_id", "organization_id"],
            ["service_catalog_entries.id", "service_catalog_entries.organization_id"],
            name="fk_svc_dep_src_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["depends_on_service_id", "organization_id"],
            ["service_catalog_entries.id", "service_catalog_entries.organization_id"],
            name="fk_svc_dep_tgt_org",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    service_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    depends_on_service_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    dependency_type: Mapped[str] = mapped_column(String(32), default="runtime", nullable=False)
