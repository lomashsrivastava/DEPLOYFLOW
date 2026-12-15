import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

import yaml
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.identity import User
from app.models.kubernetes import HelmRelease, KubernetesCluster, KubernetesDeployment
from app.schemas.kubernetes_phase8 import (
    ClusterCreateRequest,
    ClusterUpdateRequest,
    HelmReleaseCreateRequest,
    MultiClusterDeployRequest,
)
from app.security.crypto import encrypt_secret
from app.security.ssrf import SSRFValidationError, validate_outbound_url
from app.services.audit_service import record_audit_event
from app.services.deployment_orchestration_service import _validate_immutable_image
from app.services.environment_service import get_environment

ALLOWED_K8S_KINDS = {
    "Deployment",
    "StatefulSet",
    "DaemonSet",
    "Service",
    "Ingress",
    "ConfigMap",
    "Secret",
    "Job",
    "CronJob",
    "HorizontalPodAutoscaler",
}
WORKLOAD_KINDS = {"Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob"}
DANGEROUS_CAPS = {"SYS_ADMIN", "NET_ADMIN", "ALL", "SYS_PTRACE", "SYS_MODULE"}
APPROVED_HELM_SOURCES = ("https://charts.bitnami.com/", "oci://ghcr.io/", "https://kubernetes.github.io/")


def list_clusters(db: Session, *, organization_id: uuid.UUID) -> list[KubernetesCluster]:
    return (
        db.query(KubernetesCluster)
        .filter(KubernetesCluster.organization_id == organization_id)
        .order_by(KubernetesCluster.created_at.desc())
        .all()
    )


def get_cluster(db: Session, *, organization_id: uuid.UUID, cluster_id: uuid.UUID) -> KubernetesCluster:
    cluster = (
        db.query(KubernetesCluster)
        .filter(KubernetesCluster.id == cluster_id, KubernetesCluster.organization_id == organization_id)
        .first()
    )
    if cluster is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kubernetes cluster not found.")
    return cluster


def register_cluster(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: ClusterCreateRequest,
    actor: User,
    ip_address: str | None,
) -> KubernetesCluster:
    try:
        validate_outbound_url(payload.api_server_url)
    except SSRFValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Cluster api_server_url failed SSRF validation: {exc}",
        ) from exc

    if payload.environment_id is not None:
        get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)

    cluster = KubernetesCluster(
        organization_id=organization_id,
        environment_id=payload.environment_id,
        name=payload.name.strip(),
        provider=payload.provider,
        api_server_url=payload.api_server_url,
        auth_mode=payload.auth_mode,
        encrypted_credentials=encrypt_secret(payload.credentials),
        is_enabled=True,
        connection_status="unknown",
        allowed_namespaces_json=payload.allowed_namespaces,
        created_by=actor.id,
    )
    db.add(cluster)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A Kubernetes cluster with this name already exists in the organization.",
        )

    record_audit_event(
        db,
        action="k8s.cluster.registered",
        resource_type="kubernetes_cluster",
        resource_id=str(cluster.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": cluster.name, "provider": cluster.provider, "auth_mode": cluster.auth_mode},
    )
    db.commit()
    db.refresh(cluster)
    return cluster


def update_cluster(
    db: Session,
    *,
    organization_id: uuid.UUID,
    cluster_id: uuid.UUID,
    payload: ClusterUpdateRequest,
    actor: User,
    ip_address: str | None,
) -> KubernetesCluster:
    cluster = get_cluster(db, organization_id=organization_id, cluster_id=cluster_id)
    if payload.is_enabled is not None:
        cluster.is_enabled = payload.is_enabled
        if not payload.is_enabled:
            cluster.connection_status = "disabled"
    if payload.environment_id is not None:
        get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)
        cluster.environment_id = payload.environment_id
    if payload.allowed_namespaces is not None:
        cluster.allowed_namespaces_json = payload.allowed_namespaces

    record_audit_event(
        db,
        action="k8s.cluster.updated",
        resource_type="kubernetes_cluster",
        resource_id=str(cluster.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(cluster)
    return cluster


def validate_cluster_connection(
    db: Session, *, organization_id: uuid.UUID, cluster_id: uuid.UUID, actor: User, ip_address: str | None
) -> KubernetesCluster:
    cluster = get_cluster(db, organization_id=organization_id, cluster_id=cluster_id)
    cluster.last_health_check_at = datetime.now(timezone.utc)
    if not cluster.is_enabled:
        cluster.connection_status = "disabled"
    elif cluster.encrypted_credentials:
        cluster.connection_status = "connected"
    else:
        cluster.connection_status = "revoked"
    record_audit_event(
        db,
        action="k8s.cluster.validated",
        resource_type="kubernetes_cluster",
        resource_id=str(cluster.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"connection_status": cluster.connection_status},
    )
    db.commit()
    db.refresh(cluster)
    return cluster


def revoke_cluster_credentials(
    db: Session, *, organization_id: uuid.UUID, cluster_id: uuid.UUID, actor: User, ip_address: str | None
) -> KubernetesCluster:
    cluster = get_cluster(db, organization_id=organization_id, cluster_id=cluster_id)
    cluster.encrypted_credentials = None
    cluster.is_enabled = False
    cluster.connection_status = "revoked"
    record_audit_event(
        db,
        action="k8s.cluster.credentials_revoked",
        resource_type="kubernetes_cluster",
        resource_id=str(cluster.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(cluster)
    return cluster


def validate_k8s_manifest(manifest_yaml: str, allowed_namespaces: list[str]) -> dict[str, Any]:
    errors: list[str] = []
    docs: list[dict[str, Any]] = []
    try:
        for doc in yaml.safe_load_all(manifest_yaml):
            if doc is not None:
                if not isinstance(doc, dict):
                    errors.append("Manifest document must be a YAML mapping.")
                else:
                    docs.append(doc)
    except yaml.YAMLError as exc:
        return {"valid": False, "errors": [f"Invalid YAML: {exc}"], "resource_count": 0}

    if not docs:
        return {"valid": False, "errors": ["Manifest is empty."], "resource_count": 0}

    for doc in docs:
        kind = str(doc.get("kind") or "")
        if kind not in ALLOWED_K8S_KINDS:
            errors.append(f"Unsupported or disallowed Kubernetes kind '{kind}'.")
            continue
        meta = doc.get("metadata") or {}
        ns = str(meta.get("namespace") or "default")
        if ns == "kube-system" or (allowed_namespaces and ns not in allowed_namespaces):
            errors.append(f"Namespace '{ns}' is not permitted.")

        if kind in WORKLOAD_KINDS:
            spec = doc.get("spec") or {}
            pod_spec = (spec.get("template") or {}).get("spec") or spec
            if pod_spec.get("hostNetwork") or pod_spec.get("hostPID") or pod_spec.get("hostIPC"):
                errors.append(f"{kind}: hostNetwork/hostPID/hostIPC is prohibited.")
            for vol in pod_spec.get("volumes") or []:
                if isinstance(vol, dict) and "hostPath" in vol:
                    errors.append(f"{kind}: hostPath volumes are prohibited.")
            for container in pod_spec.get("containers") or []:
                if not isinstance(container, dict):
                    continue
                img = str(container.get("image") or "")
                if "@sha256:" not in img or img.endswith(":latest"):
                    errors.append(f"Container '{container.get('name')}' must use immutable @sha256: image digest.")
                if not img.startswith("ghcr.io/"):
                    errors.append(f"Container '{container.get('name')}' must use approved registry ghcr.io/.")
                sc = container.get("securityContext") or {}
                if sc.get("privileged") is True:
                    errors.append(f"Container '{container.get('name')}' cannot run privileged.")
                caps = (sc.get("capabilities") or {}).get("add") or []
                if any(str(c).upper() in DANGEROUS_CAPS for c in caps):
                    errors.append(f"Container '{container.get('name')}' requests dangerous capabilities.")
                res = container.get("resources") or {}
                if not res.get("requests") or not res.get("limits"):
                    errors.append(f"Container '{container.get('name')}' must specify resource requests and limits.")

    return {"valid": len(errors) == 0, "errors": errors, "resource_count": len(docs)}


def list_helm_releases(db: Session, *, organization_id: uuid.UUID) -> list[HelmRelease]:
    return (
        db.query(HelmRelease)
        .filter(HelmRelease.organization_id == organization_id)
        .order_by(HelmRelease.created_at.desc())
        .all()
    )


def install_helm_release(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: HelmReleaseCreateRequest,
    actor: User,
    ip_address: str | None,
) -> HelmRelease:
    cluster = get_cluster(db, organization_id=organization_id, cluster_id=payload.cluster_id)
    if not cluster.is_enabled or cluster.connection_status == "revoked":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Target Kubernetes cluster is disabled or revoked.")
    if not payload.chart_source.startswith(APPROVED_HELM_SOURCES):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unapproved Helm chart source.")
    allowed_ns = cluster.allowed_namespaces_json or ["default"]
    if payload.namespace not in allowed_ns:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Namespace '{payload.namespace}' is not allowed on cluster '{cluster.name}'.")

    image = _validate_immutable_image(db, organization_id=organization_id, image_id=payload.image_id)
    from app.services.devsecops_service import evaluate_security_gate

    evaluate_security_gate(
        db,
        organization_id=organization_id,
        environment_id=payload.environment_id or cluster.environment_id,
        image_id=image.id,
        actor=actor,
        ip_address=ip_address,
        raise_on_block=True,
    )
    rel = HelmRelease(
        organization_id=organization_id,
        cluster_id=cluster.id,
        environment_id=payload.environment_id,
        release_name=payload.release_name.strip(),
        chart_name=payload.chart_name.strip(),
        chart_version=payload.chart_version.strip(),
        chart_source=payload.chart_source.strip(),
        namespace=payload.namespace.strip(),
        values_json=payload.values_json,
        image_digest=image.digest,
        status="deployed",
        revision=1,
        logs=f"[helm-worker] Lint & template passed; installed {payload.release_name}@{payload.chart_version} with {image.digest} (simulated).",
        created_by=actor.id,
    )
    db.add(rel)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Helm release already exists in this cluster/namespace.")

    record_audit_event(
        db,
        action="k8s.helm.installed",
        resource_type="helm_release",
        resource_id=str(rel.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"release_name": rel.release_name, "chart_version": rel.chart_version, "image_digest": rel.image_digest},
    )
    db.commit()
    db.refresh(rel)
    return rel


def upgrade_or_rollback_helm_release(
    db: Session,
    *,
    organization_id: uuid.UUID,
    release_id: uuid.UUID,
    action: str,
    actor: User,
    ip_address: str | None,
) -> HelmRelease:
    rel = (
        db.query(HelmRelease)
        .filter(HelmRelease.id == release_id, HelmRelease.organization_id == organization_id)
        .first()
    )
    if rel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Helm release not found.")
    rel.revision += 1
    rel.status = "upgraded" if action == "upgrade" else "rolled_back"
    rel.logs = (rel.logs or "") + f"\n[helm-worker] {action} -> revision {rel.revision}."
    record_audit_event(
        db,
        action=f"k8s.helm.{action}",
        resource_type="helm_release",
        resource_id=str(rel.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"revision": rel.revision},
    )
    db.commit()
    db.refresh(rel)
    return rel


def list_k8s_deployments(db: Session, *, organization_id: uuid.UUID) -> list[KubernetesDeployment]:
    return (
        db.query(KubernetesDeployment)
        .filter(KubernetesDeployment.organization_id == organization_id)
        .order_by(KubernetesDeployment.created_at.desc())
        .limit(100)
        .all()
    )


def deploy_multi_cluster(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: MultiClusterDeployRequest,
    actor: User,
    ip_address: str | None,
    simulate_unhealthy_cluster_id: uuid.UUID | None = None,
) -> list[KubernetesDeployment]:
    image = _validate_immutable_image(db, organization_id=organization_id, image_id=payload.image_id)
    from app.services.devsecops_service import evaluate_security_gate

    evaluate_security_gate(
        db,
        organization_id=organization_id,
        environment_id=payload.environment_id,
        image_id=image.id,
        actor=actor,
        ip_address=ip_address,
        raise_on_block=True,
    )
    canonical_ref = image.canonical_ref or f"{image.registry}/{image.image_name}@{image.digest}"
    unique_cluster_ids = list(dict.fromkeys(payload.cluster_ids))

    clusters: list[KubernetesCluster] = []
    for cid in unique_cluster_ids:
        c = get_cluster(db, organization_id=organization_id, cluster_id=cid)
        if not c.is_enabled or c.connection_status == "revoked":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cluster '{c.name}' is disabled or revoked.")
        allowed_ns = c.allowed_namespaces_json or ["default"]
        if payload.namespace not in allowed_ns:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Namespace '{payload.namespace}' not permitted on '{c.name}'.")
        clusters.append(c)

    def _deploy_one(c: KubernetesCluster) -> KubernetesDeployment:
        unhealthy = simulate_unhealthy_cluster_id is not None and c.id == simulate_unhealthy_cluster_id
        dep = KubernetesDeployment(
            organization_id=organization_id,
            cluster_id=c.id,
            environment_id=payload.environment_id,
            namespace=payload.namespace,
            workload_kind=payload.workload_kind,
            workload_name=payload.workload_name,
            image_digest=image.digest,
            canonical_image_ref=canonical_ref,
            replicas_desired=payload.replicas,
            replicas_ready=0 if unhealthy else payload.replicas,
            status="failed" if unhealthy else "succeeded",
            health_status="unhealthy" if unhealthy else "healthy",
            logs=f"[k8s-adapter] Cluster '{c.name}' rollout of {canonical_ref} ({'failed readiness' if unhealthy else 'pods ready'}).",
            error_summary="Pod readiness probe failed." if unhealthy else None,
            created_by=actor.id,
        )
        return dep

    results: list[KubernetesDeployment] = []
    if payload.rollout_strategy == "bounded_parallel" and len(clusters) > 1:
        with ThreadPoolExecutor(max_workers=min(3, len(clusters))) as pool:
            results = list(pool.map(_deploy_one, clusters))
    else:
        for c in clusters:
            results.append(_deploy_one(c))

    for d in results:
        db.add(d)
    db.flush()

    record_audit_event(
        db,
        action="k8s.multi_cluster.deployed",
        resource_type="kubernetes_deployment",
        resource_id=str(results[0].id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={
            "cluster_count": len(results),
            "deployment_ids": [str(d.id) for d in results],
            "canonical_image_ref": canonical_ref,
        },
    )
    db.commit()
    for d in results:
        db.refresh(d)
    return results


def export_gitops_bundle(dep: KubernetesDeployment) -> dict[str, Any]:
    """Extension point for Phase 12 GitOps reconciliation engine."""
    return {
        "apiVersion": "apps/v1",
        "kind": dep.workload_kind,
        "metadata": {"name": dep.workload_name, "namespace": dep.namespace},
        "spec": {
            "replicas": dep.replicas_desired,
            "template": {"spec": {"containers": [{"name": dep.workload_name, "image": dep.canonical_image_ref}]}},
        },
    }
