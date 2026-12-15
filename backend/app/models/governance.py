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


class GovernancePolicy(Base, TimestampMixin):
    __tablename__ = "governance_policies"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_gov_pol_id_org"),
        UniqueConstraint("organization_id", "name", name="uq_gov_pol_org_name"),
        CheckConstraint("enforcement_mode IN ('audit', 'warn', 'block')", name="ck_gov_pol_mode"),
        CheckConstraint("adapter_mode IN ('local', 'opa')", name="ck_gov_pol_adapter"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    enforcement_mode: Mapped[str] = mapped_column(String(16), default="block", nullable=False)
    adapter_mode: Mapped[str] = mapped_column(String(16), default="local", nullable=False)
    rego_source: Mapped[str] = mapped_column(Text, nullable=False)
    rules_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class GovernancePolicyDecision(Base):
    __tablename__ = "governance_policy_decisions"
    __table_args__ = (
        CheckConstraint("enforcement_mode IN ('audit', 'warn', 'block')", name="ck_gov_dec_mode"),
        CheckConstraint("decision IN ('allowed', 'warned', 'blocked')", name="ck_gov_dec_result"),
        CheckConstraint("adapter_mode IN ('local', 'opa')", name="ck_gov_dec_adapter"),
        ForeignKeyConstraint(
            ["policy_id", "organization_id"],
            ["governance_policies.id", "governance_policies.organization_id"],
            ondelete="CASCADE",
            name="fk_gov_dec_pol_org",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(128), nullable=False)
    enforcement_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    adapter_mode: Mapped[str] = mapped_column(String(16), default="local", nullable=False)
    violations_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class VaultSecretReference(Base, TimestampMixin):
    __tablename__ = "vault_secret_references"
    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_vault_ref_org_name"),
        CheckConstraint("status IN ('active', 'rotated', 'revoked')", name="ck_vault_ref_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    vault_path: Mapped[str] = mapped_column(String(255), nullable=False)
    kv_version: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    secret_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    auth_method: Mapped[str] = mapped_column(String(32), default="approle", nullable=False)
    lease_seconds: Mapped[int] = mapped_column(Integer, default=3600, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    last_accessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OIDCProviderConfig(Base, TimestampMixin):
    __tablename__ = "oidc_provider_configs"
    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_oidc_org_name"),
        CheckConstraint("default_role IN ('viewer', 'developer', 'admin')", name="ck_oidc_default_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    issuer_url: Mapped[str] = mapped_column(String(512), nullable=False)
    client_id: Mapped[str] = mapped_column(String(255), nullable=False)
    audience: Mapped[str] = mapped_column(String(255), nullable=False)
    discovery_url: Mapped[str] = mapped_column(String(512), nullable=False)
    default_role: Mapped[str] = mapped_column(String(32), default="viewer", nullable=False)
    allow_owner_mapping: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
