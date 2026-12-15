import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, utcnow


class ArtifactProvenance(Base, TimestampMixin):
    __tablename__ = "artifact_provenances"
    __table_args__ = (
        UniqueConstraint("organization_id", "image_id", name="uq_prov_org_image"),
        CheckConstraint(
            "verification_status IN ('verified', 'unverified', 'simulated', 'failed')",
            name="ck_prov_ver_status",
        ),
        ForeignKeyConstraint(
            ["image_id", "organization_id"],
            ["container_images.id", "container_images.organization_id"],
            ondelete="CASCADE",
            name="fk_prov_img_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    image_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    source_repository: Mapped[str] = mapped_column(String(255), nullable=False)
    source_commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    pipeline_execution_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    builder_identity: Mapped[str] = mapped_column(String(255), nullable=False)
    provenance_format: Mapped[str] = mapped_column(String(64), default="slsa-provenance-v1", nullable=False)
    slsa_level_claimed: Mapped[str] = mapped_column(String(64), default="SLSA_SIMULATED", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="simulated", nullable=False)
    sbom_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    scan_refs_json: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    provenance_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class ArtifactTrustDecision(Base):
    __tablename__ = "artifact_trust_decisions"
    __table_args__ = (
        CheckConstraint("enforcement_mode IN ('audit', 'warn', 'block')", name="ck_trust_mode"),
        CheckConstraint("decision IN ('allowed', 'warned', 'blocked')", name="ck_trust_decision"),
        ForeignKeyConstraint(
            ["image_id", "organization_id"],
            ["container_images.id", "container_images.organization_id"],
            ondelete="CASCADE",
            name="fk_trust_img_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    image_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    enforcement_mode: Mapped[str] = mapped_column(String(16), default="block", nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    reasons_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
