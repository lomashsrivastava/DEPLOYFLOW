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


class VulnerabilityRecord(Base):
    __tablename__ = "vulnerabilities"
    __table_args__ = (
        UniqueConstraint("organization_id", "image_digest", "cve_id", "package_name", name="uq_vuln_org_digest_cve_pkg"),
        CheckConstraint("severity IN ('critical', 'high', 'medium', 'low', 'info')", name="ck_vuln_severity"),
        CheckConstraint("resolution_status IN ('open', 'fixed', 'accepted_risk', 'false_positive')", name="ck_vuln_resolution"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    image_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    image_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    cve_id: Mapped[str] = mapped_column(String(64), nullable=False)
    package_name: Mapped[str] = mapped_column(String(128), nullable=False)
    installed_version: Mapped[str] = mapped_column(String(64), nullable=False)
    fixed_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    scanner: Mapped[str] = mapped_column(String(32), default="trivy", nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    first_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SecurityPolicy(Base, TimestampMixin):
    __tablename__ = "security_policies"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_sec_policy_id_org"),
        UniqueConstraint("organization_id", "name", name="uq_sec_policy_org_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    block_critical_vulns: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_high_vulns: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    require_sbom: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_verified_digest: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_signed_image: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    require_secret_scan: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_iac_scan: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SecurityPolicyException(Base, TimestampMixin):
    __tablename__ = "security_policy_exceptions"
    __table_args__ = (
        CheckConstraint("scope_type IN ('image', 'repository', 'release', 'environment')", name="ck_sec_exc_scope"),
        CheckConstraint("status IN ('pending', 'approved', 'rejected', 'expired')", name="ck_sec_exc_status"),
        ForeignKeyConstraint(
            ["policy_id", "organization_id"],
            ["security_policies.id", "security_policies.organization_id"],
            ondelete="CASCADE",
            name="fk_sec_exc_policy_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    scope_type: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_id: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    requested_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ImageSignature(Base):
    __tablename__ = "image_signatures"
    __table_args__ = (
        ForeignKeyConstraint(
            ["image_id", "organization_id"],
            ["container_images.id", "container_images.organization_id"],
            ondelete="CASCADE",
            name="fk_img_sig_image_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    image_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    signer_identity: Mapped[str] = mapped_column(String(255), nullable=False)
    tool: Mapped[str] = mapped_column(String(32), default="cosign", nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    attestation_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    provenance_summary: Mapped[str] = mapped_column(String(512), nullable=False)
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class NotificationPreference(Base, TimestampMixin):
    __tablename__ = "notification_preferences"
    __table_args__ = (
        UniqueConstraint("organization_id", "channel", name="uq_notif_pref_org_channel"),
        CheckConstraint("channel IN ('email', 'slack', 'teams')", name="ck_notif_pref_channel"),
        CheckConstraint("min_severity IN ('info', 'warning', 'critical')", name="ck_notif_pref_sev"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    min_severity: Mapped[str] = mapped_column(String(16), default="warning", nullable=False)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
