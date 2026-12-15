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
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class KubernetesCluster(TimestampMixin, Base):
    __tablename__ = "kubernetes_clusters"
    __table_args__ = (
        CheckConstraint("auth_mode IN ('oidc', 'token', 'kubeconfig')", name="ck_k8s_cluster_auth_mode"),
        CheckConstraint(
            "connection_status IN ('unknown', 'connected', 'invalid', 'disabled', 'revoked')",
            name="ck_k8s_cluster_conn_status",
        ),
        CheckConstraint("provider IN ('eks', 'gke', 'aks', 'kind', 'generic')", name="ck_k8s_cluster_provider"),
        ForeignKeyConstraint(
            ["environment_id", "organization_id"],
            ["deployment_environments.id", "deployment_environments.organization_id"],
            name="fk_k8s_cluster_env_org",
            ondelete="SET NULL",
        ),
        UniqueConstraint("id", "organization_id", name="uq_k8s_cluster_id_org"),
        UniqueConstraint("organization_id", "name", name="uq_k8s_cluster_org_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    api_server_url: Mapped[str] = mapped_column(String(512), nullable=False)
    auth_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    encrypted_credentials: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    connection_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    allowed_namespaces_json: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    last_health_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class HelmRelease(TimestampMixin, Base):
    __tablename__ = "helm_releases"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'deployed', 'upgraded', 'rolled_back', 'failed')", name="ck_helm_rel_status"),
        ForeignKeyConstraint(
            ["cluster_id", "organization_id"],
            ["kubernetes_clusters.id", "kubernetes_clusters.organization_id"],
            name="fk_helm_cluster_org",
            ondelete="CASCADE",
        ),
        UniqueConstraint("cluster_id", "namespace", "release_name", name="uq_helm_cluster_ns_name"),
        UniqueConstraint("id", "organization_id", name="uq_helm_rel_id_org"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cluster_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    environment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    release_name: Mapped[str] = mapped_column(String(120), nullable=False)
    chart_name: Mapped[str] = mapped_column(String(255), nullable=False)
    chart_version: Mapped[str] = mapped_column(String(64), nullable=False)
    chart_source: Mapped[str] = mapped_column(String(512), nullable=False)
    namespace: Mapped[str] = mapped_column(String(64), nullable=False)
    values_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    image_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    logs: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class KubernetesDeployment(TimestampMixin, Base):
    __tablename__ = "kubernetes_deployments"
    __table_args__ = (
        CheckConstraint("health_status IN ('healthy', 'unhealthy', 'unknown')", name="ck_k8s_dep_health"),
        CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')", name="ck_k8s_dep_status"),
        ForeignKeyConstraint(
            ["cluster_id", "organization_id"],
            ["kubernetes_clusters.id", "kubernetes_clusters.organization_id"],
            name="fk_k8s_dep_cluster_org",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cluster_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    environment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    deployment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    namespace: Mapped[str] = mapped_column(String(64), nullable=False)
    workload_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    workload_name: Mapped[str] = mapped_column(String(120), nullable=False)
    image_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    canonical_image_ref: Mapped[str] = mapped_column(String(512), nullable=False)
    replicas_desired: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    replicas_ready: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    health_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    logs: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
