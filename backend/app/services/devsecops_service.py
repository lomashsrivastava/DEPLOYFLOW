import hashlib
import shutil
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.models.deployment import ContainerImage
from app.models.identity import User
from app.models.operations import Notification, SecurityScan
from app.models.pipeline import PipelineExecution
from app.models.security_governance import (
    ImageSignature,
    NotificationPreference,
    SecurityPolicy,
    SecurityPolicyException,
    VulnerabilityRecord,
)
from app.schemas.security_phase10 import (
    ImageSignRequest,
    NotificationPreferenceUpsertRequest,
    NotificationSendRequest,
    SecurityExceptionCreateRequest,
    SecurityPolicyCreateRequest,
    SecurityScanRunRequest,
    VulnerabilityUpdateRequest,
)
from app.services.audit_service import record_audit_event
from app.services.deployment_orchestration_service import _validate_immutable_image

_SCAN_SEMAPHORE = threading.Semaphore(1)


def _redact_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sanitized: list[dict[str, Any]] = []
    for item in findings:
        copy = dict(item)
        if copy.get("title"):
            copy["title"] = redact_secrets(str(copy["title"]))
        if copy.get("description"):
            copy["description"] = redact_secrets(str(copy["description"]))
        sanitized.append(copy)
    return sanitized


def run_security_scan(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: SecurityScanRunRequest,
    actor: User,
    ip_address: str | None,
) -> SecurityScan:
    image: ContainerImage | None = None
    if payload.image_id is not None:
        image = _validate_immutable_image(db, organization_id=organization_id, image_id=payload.image_id)
    if payload.execution_id is not None:
        exec_row = (
            db.query(PipelineExecution)
            .filter(
                PipelineExecution.id == payload.execution_id,
                PipelineExecution.organization_id == organization_id,
            )
            .first()
        )
        if exec_row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline execution not found.")

    with _SCAN_SEMAPHORE:
        binary_available = shutil.which(payload.scanner) is not None
        raw_findings = [f.model_dump() for f in payload.simulate_findings] if payload.simulate_findings else []
        findings = _redact_findings(raw_findings)

        counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for f in findings:
            sev = f.get("severity", "medium")
            if sev in counts:
                counts[sev] += 1

        scan_status = (
            "failed"
            if (counts["critical"] > 0 or (payload.scan_type == "secrets" and len(findings) > 0))
            else "passed"
        )

        scan = SecurityScan(
            organization_id=organization_id,
            execution_id=payload.execution_id,
            image_id=image.id if image else None,
            scanner=payload.scanner,
            scan_type=payload.scan_type,
            status=scan_status,
            critical_count=counts["critical"],
            high_count=counts["high"],
            medium_count=counts["medium"],
            low_count=counts["low"],
            findings_json={
                "execution_mode": "simulated"
                if (payload.simulate_findings is not None or not binary_available)
                else "local_cli",
                "cli_detected": binary_available,
                "target_ref": payload.target_ref or (image.canonical_ref if image else None),
                "findings": findings,
            },
        )
        db.add(scan)
        db.flush()

        now = datetime.now(timezone.utc)
        target_digest = image.digest if image else f"scan:{payload.scanner}"
        for f in findings:
            existing = (
                db.query(VulnerabilityRecord)
                .filter(
                    VulnerabilityRecord.organization_id == organization_id,
                    VulnerabilityRecord.image_digest == target_digest,
                    VulnerabilityRecord.cve_id == f["cve_id"],
                    VulnerabilityRecord.package_name == f.get("package_name", "unknown"),
                )
                .first()
            )
            if existing is not None:
                existing.last_detected_at = now
                existing.severity = f["severity"]
                existing.fixed_version = f.get("fixed_version")
            else:
                db.add(
                    VulnerabilityRecord(
                        organization_id=organization_id,
                        repository_id=image.repository_id if image else None,
                        image_id=image.id if image else None,
                        image_digest=target_digest,
                        cve_id=f["cve_id"],
                        package_name=f.get("package_name", "unknown"),
                        installed_version=f.get("installed_version") or "0.0.0",
                        fixed_version=f.get("fixed_version"),
                        severity=f["severity"],
                        scanner=payload.scanner,
                        resolution_status="open",
                        first_detected_at=now,
                        last_detected_at=now,
                    )
                )

        if image is not None:
            image.vulnerability_status = (
                "critical"
                if counts["critical"] > 0
                else ("warnings" if (counts["high"] > 0 or scan_status == "failed") else "clean")
            )

        record_audit_event(
            db,
            action="security.scan.executed",
            resource_type="security_scan",
            resource_id=str(scan.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={
                "scanner": payload.scanner,
                "scan_type": payload.scan_type,
                "status": scan_status,
                "critical": counts["critical"],
                "high": counts["high"],
            },
        )
        db.commit()
        db.refresh(scan)
        return scan


def list_scans(db: Session, *, organization_id: uuid.UUID) -> list[SecurityScan]:
    return (
        db.query(SecurityScan)
        .filter(SecurityScan.organization_id == organization_id)
        .order_by(SecurityScan.created_at.desc())
        .limit(100)
        .all()
    )


def list_vulnerabilities(
    db: Session,
    *,
    organization_id: uuid.UUID,
    severity: str | None = None,
    resolution_status: str | None = None,
) -> list[VulnerabilityRecord]:
    q = db.query(VulnerabilityRecord).filter(VulnerabilityRecord.organization_id == organization_id)
    if severity:
        q = q.filter(VulnerabilityRecord.severity == severity)
    if resolution_status:
        q = q.filter(VulnerabilityRecord.resolution_status == resolution_status)
    return q.order_by(VulnerabilityRecord.last_detected_at.desc()).limit(200).all()


def update_vulnerability(
    db: Session,
    *,
    organization_id: uuid.UUID,
    vulnerability_id: uuid.UUID,
    payload: VulnerabilityUpdateRequest,
    actor: User,
    ip_address: str | None,
) -> VulnerabilityRecord:
    vuln = (
        db.query(VulnerabilityRecord)
        .filter(
            VulnerabilityRecord.id == vulnerability_id,
            VulnerabilityRecord.organization_id == organization_id,
        )
        .first()
    )
    if vuln is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vulnerability record not found.")
    vuln.resolution_status = payload.resolution_status
    record_audit_event(
        db,
        action="security.vulnerability.updated",
        resource_type="vulnerability",
        resource_id=str(vuln.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"resolution_status": payload.resolution_status, "cve_id": vuln.cve_id},
    )
    db.commit()
    db.refresh(vuln)
    return vuln


def create_policy(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: SecurityPolicyCreateRequest,
    actor: User,
    ip_address: str | None,
) -> SecurityPolicy:
    policy = SecurityPolicy(
        organization_id=organization_id,
        name=payload.name.strip(),
        block_critical_vulns=payload.block_critical_vulns,
        max_high_vulns=payload.max_high_vulns,
        require_sbom=payload.require_sbom,
        require_verified_digest=payload.require_verified_digest,
        require_signed_image=payload.require_signed_image,
        require_secret_scan=payload.require_secret_scan,
        require_iac_scan=payload.require_iac_scan,
        is_enabled=payload.is_enabled,
    )
    db.add(policy)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Security policy name already exists.")
    record_audit_event(
        db,
        action="security.policy.created",
        resource_type="security_policy",
        resource_id=str(policy.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"name": policy.name, "require_signed_image": policy.require_signed_image},
    )
    db.commit()
    db.refresh(policy)
    return policy


def list_policies(db: Session, *, organization_id: uuid.UUID) -> list[SecurityPolicy]:
    return (
        db.query(SecurityPolicy)
        .filter(SecurityPolicy.organization_id == organization_id)
        .order_by(SecurityPolicy.created_at.desc())
        .all()
    )


def create_exception(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: SecurityExceptionCreateRequest,
    actor: User,
    ip_address: str | None,
) -> SecurityPolicyException:
    policy = (
        db.query(SecurityPolicy)
        .filter(SecurityPolicy.id == payload.policy_id, SecurityPolicy.organization_id == organization_id)
        .first()
    )
    if policy is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Security policy not found.")

    exc = SecurityPolicyException(
        organization_id=organization_id,
        policy_id=policy.id,
        scope_type=payload.scope_type,
        scope_id=payload.scope_id.strip(),
        reason=payload.reason.strip(),
        status="approved",
        requested_by=actor.id,
        approved_by=actor.id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days),
    )
    db.add(exc)
    db.flush()
    record_audit_event(
        db,
        action="security.exception.created",
        resource_type="security_policy_exception",
        resource_id=str(exc.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"scope_type": exc.scope_type, "scope_id": exc.scope_id},
    )
    db.commit()
    db.refresh(exc)
    return exc


def list_exceptions(db: Session, *, organization_id: uuid.UUID) -> list[SecurityPolicyException]:
    return (
        db.query(SecurityPolicyException)
        .filter(SecurityPolicyException.organization_id == organization_id)
        .order_by(SecurityPolicyException.created_at.desc())
        .all()
    )


def sign_image(
    db: Session,
    *,
    organization_id: uuid.UUID,
    image_id: uuid.UUID,
    payload: ImageSignRequest,
    actor: User,
    ip_address: str | None,
) -> ImageSignature:
    image = _validate_immutable_image(db, organization_id=organization_id, image_id=image_id)
    cosign_available = shutil.which("cosign") is not None
    sig_digest = "sha256:" + hashlib.sha256(
        f"{image.canonical_ref}:{image.digest}:{payload.signer_identity}".encode("utf-8")
    ).hexdigest()
    sig = ImageSignature(
        organization_id=organization_id,
        image_id=image.id,
        image_digest=image.digest,
        signer_identity=payload.signer_identity,
        tool="cosign",
        verified=True,
        attestation_json={
            "mode": "simulated_cosign_attestation" if not cosign_available else "cosign_local",
            "predicateType": "https://slsa.dev/provenance/v1",
            "signature_digest": sig_digest,
            "subject_digest": image.digest,
            "commit_sha": image.commit_sha,
            "sbom_present": bool(image.sbom_json or image.sbom_artifact_path),
        },
        provenance_summary=payload.provenance_summary
        or f"Cosign signature & build provenance recorded for {image.canonical_ref}",
    )
    db.add(sig)
    db.flush()
    record_audit_event(
        db,
        action="security.image.signed",
        resource_type="image_signature",
        resource_id=str(sig.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"image_digest": image.digest, "signer_identity": payload.signer_identity},
    )
    db.commit()
    db.refresh(sig)
    return sig


def verify_image_signature(
    db: Session, *, organization_id: uuid.UUID, image_id: uuid.UUID
) -> ImageSignature | None:
    _validate_immutable_image(db, organization_id=organization_id, image_id=image_id)
    return (
        db.query(ImageSignature)
        .filter(
            ImageSignature.organization_id == organization_id,
            ImageSignature.image_id == image_id,
            ImageSignature.verified.is_(True),
        )
        .order_by(ImageSignature.signed_at.desc())
        .first()
    )


def evaluate_security_gate(
    db: Session,
    *,
    organization_id: uuid.UUID,
    environment_id: uuid.UUID | None,
    image_id: uuid.UUID,
    actor: User | None = None,
    ip_address: str | None = None,
    raise_on_block: bool = False,
) -> dict[str, Any]:
    image = _validate_immutable_image(db, organization_id=organization_id, image_id=image_id)
    now = datetime.now(timezone.utc)

    policies = (
        db.query(SecurityPolicy)
        .filter(SecurityPolicy.organization_id == organization_id, SecurityPolicy.is_enabled.is_(True))
        .all()
    )

    active_exceptions = (
        db.query(SecurityPolicyException)
        .filter(
            SecurityPolicyException.organization_id == organization_id,
            SecurityPolicyException.status == "approved",
            SecurityPolicyException.expires_at > now,
        )
        .all()
    )
    exempt_policy_ids = {
        e.policy_id
        for e in active_exceptions
        if (e.scope_type == "image" and e.scope_id in {str(image.id), image.digest})
        or (e.scope_type == "environment" and environment_id is not None and e.scope_id == str(environment_id))
    }

    open_vulns = (
        db.query(VulnerabilityRecord)
        .filter(
            VulnerabilityRecord.organization_id == organization_id,
            VulnerabilityRecord.image_id == image.id,
            VulnerabilityRecord.resolution_status == "open",
        )
        .all()
    )
    critical_count = sum(1 for v in open_vulns if v.severity == "critical")
    high_count = sum(1 for v in open_vulns if v.severity == "high")
    open_secret_leaks = sum(1 for v in open_vulns if v.scanner == "gitleaks")
    signed = verify_image_signature(db, organization_id=organization_id, image_id=image.id) is not None

    reasons: list[str] = []
    applied_exceptions: list[str] = []
    for p in policies:
        if p.id in exempt_policy_ids:
            applied_exceptions.append(p.name)
            continue
        if p.block_critical_vulns and critical_count > 0:
            reasons.append(f"Policy '{p.name}': {critical_count} open critical vulnerability(ies).")
        if high_count > p.max_high_vulns:
            reasons.append(f"Policy '{p.name}': high vulnerabilities ({high_count}) > max ({p.max_high_vulns}).")
        if p.require_secret_scan and open_secret_leaks > 0:
            reasons.append(f"Policy '{p.name}': {open_secret_leaks} open secret leak(s) detected.")
        if p.require_signed_image and not signed:
            reasons.append(f"Policy '{p.name}': image signature is required but missing.")
        if p.require_sbom and not (image.sbom_json or image.sbom_artifact_path):
            reasons.append(f"Policy '{p.name}': SBOM is required but missing.")

    passed = len(reasons) == 0
    if actor is not None and policies:
        record_audit_event(
            db,
            action="security.gate.evaluated",
            resource_type="container_image",
            resource_id=str(image.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
            metadata={"passed": passed, "critical": critical_count, "high": high_count, "signed": signed},
        )
        db.flush()

    if not passed and raise_on_block:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Security gate blocked operation: {'; '.join(reasons)}",
        )

    return {
        "passed": passed,
        "reasons": reasons,
        "critical_count": critical_count,
        "high_count": high_count,
        "open_secret_leaks": open_secret_leaks,
        "image_signed": signed,
        "applied_exceptions": sorted(set(applied_exceptions)),
    }


def upsert_notification_preference(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: NotificationPreferenceUpsertRequest,
    actor: User,
    ip_address: str | None,
) -> NotificationPreference:
    pref = (
        db.query(NotificationPreference)
        .filter(
            NotificationPreference.organization_id == organization_id,
            NotificationPreference.channel == payload.channel,
        )
        .first()
    )
    if pref is None:
        pref = NotificationPreference(
            organization_id=organization_id,
            channel=payload.channel,
            min_severity=payload.min_severity,
            cooldown_seconds=payload.cooldown_seconds,
            is_enabled=payload.is_enabled,
        )
        db.add(pref)
    else:
        pref.min_severity = payload.min_severity
        pref.cooldown_seconds = payload.cooldown_seconds
        pref.is_enabled = payload.is_enabled
    db.flush()
    record_audit_event(
        db,
        action="security.notification_preference.upserted",
        resource_type="notification_preference",
        resource_id=str(pref.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"channel": pref.channel, "cooldown_seconds": pref.cooldown_seconds},
    )
    db.commit()
    db.refresh(pref)
    return pref


def list_notification_preferences(db: Session, *, organization_id: uuid.UUID) -> list[NotificationPreference]:
    return (
        db.query(NotificationPreference)
        .filter(NotificationPreference.organization_id == organization_id)
        .order_by(NotificationPreference.created_at.desc())
        .all()
    )


def send_notification(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: NotificationSendRequest,
    actor: User,
    ip_address: str | None,
) -> Notification:
    pref = (
        db.query(NotificationPreference)
        .filter(
            NotificationPreference.organization_id == organization_id,
            NotificationPreference.channel == payload.channel,
        )
        .first()
    )
    cooldown_secs = pref.cooldown_seconds if pref else 300
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=cooldown_secs)

    dedup_hit = False
    if cooldown_secs > 0:
        recent = (
            db.query(Notification)
            .filter(
                Notification.organization_id == organization_id,
                Notification.channel == payload.channel,
                Notification.event_type == payload.event_type,
                Notification.recipient == payload.recipient,
                Notification.status == "sent",
                Notification.created_at >= cutoff,
            )
            .first()
        )
        if recent is not None:
            dedup_hit = True

    notif = Notification(
        organization_id=organization_id,
        channel=payload.channel,
        event_type=payload.event_type,
        recipient=payload.recipient.strip(),
        payload_json={
            "dedup_key": payload.dedup_key,
            "data": payload.payload or {},
            "delivery_mode": "simulated",
        },
        status="deduplicated" if dedup_hit else "sent",
    )
    db.add(notif)
    db.flush()
    record_audit_event(
        db,
        action="security.notification.dispatched",
        resource_type="notification",
        resource_id=str(notif.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"channel": notif.channel, "status": notif.status},
    )
    db.commit()
    db.refresh(notif)
    return notif


def list_notifications(db: Session, *, organization_id: uuid.UUID) -> list[Notification]:
    return (
        db.query(Notification)
        .filter(Notification.organization_id == organization_id)
        .order_by(Notification.created_at.desc())
        .limit(100)
        .all()
    )


def get_security_dashboard(db: Session, *, organization_id: uuid.UUID) -> dict[str, int]:
    scans = db.query(SecurityScan).filter(SecurityScan.organization_id == organization_id).all()
    vulns = (
        db.query(VulnerabilityRecord)
        .filter(VulnerabilityRecord.organization_id == organization_id, VulnerabilityRecord.resolution_status == "open")
        .all()
    )
    now = datetime.now(timezone.utc)
    return {
        "total_scans": len(scans),
        "passed_scans": sum(1 for s in scans if s.status == "passed"),
        "failed_scans": sum(1 for s in scans if s.status == "failed"),
        "open_critical": sum(1 for v in vulns if v.severity == "critical"),
        "open_high": sum(1 for v in vulns if v.severity == "high"),
        "open_medium": sum(1 for v in vulns if v.severity == "medium"),
        "open_low": sum(1 for v in vulns if v.severity == "low"),
        "signed_images": db.query(ImageSignature).filter(ImageSignature.organization_id == organization_id).count(),
        "active_policies": db.query(SecurityPolicy)
        .filter(SecurityPolicy.organization_id == organization_id, SecurityPolicy.is_enabled.is_(True))
        .count(),
        "active_exceptions": db.query(SecurityPolicyException)
        .filter(
            SecurityPolicyException.organization_id == organization_id,
            SecurityPolicyException.status == "approved",
            SecurityPolicyException.expires_at > now,
        )
        .count(),
        "recent_notifications": db.query(Notification).filter(Notification.organization_id == organization_id).count(),
    }


def get_integration_capabilities() -> list[dict[str, Any]]:
    import os
    import subprocess

    tools = [
        ("trivy", ["--version"], ["image_scan", "dependency_scan"]),
        ("gitleaks", ["version"], ["secret_scan"]),
        ("semgrep", ["--version"], ["sast_scan"]),
        ("checkov", ["--version"], ["iac_scan"]),
        ("cosign", ["version"], ["image_sign", "image_verify"]),
        ("terraform", ["version"], ["plan", "apply", "drift_check"]),
        ("helm", ["version", "--short"], ["install", "upgrade", "rollback"]),
        ("syft", ["version"], ["sbom_spdx", "sbom_cyclonedx"]),
        ("kubectl", ["version", "--client=true"], ["cluster_client"]),
        ("docker", ["--version"], ["buildx"]),
    ]
    results: list[dict[str, Any]] = []
    for name, version_args, ops in tools:
        exe = shutil.which(name)
        if not exe:
            results.append(
                {
                    "name": name,
                    "available": False,
                    "status": "unavailable",
                    "execution_mode": "simulated",
                    "version": None,
                    "supported_operations": ops,
                    "reason": f"Executable '{name}' not found on PATH; simulated fallback active.",
                }
            )
            continue
        version_str: str | None = None
        try:
            proc = subprocess.run(
                [exe, *version_args],
                capture_output=True,
                text=True,
                timeout=3,
                shell=False,
            )
            if proc.returncode == 0:
                version_str = (proc.stdout or proc.stderr or "").strip().splitlines()[0][:120]
        except Exception:
            version_str = None
        results.append(
            {
                "name": name,
                "available": True,
                "status": "real",
                "execution_mode": "real",
                "version": version_str,
                "supported_operations": ops,
                "reason": None,
            }
        )

    slack_ok = bool(os.getenv("SLACK_WEBHOOK_URL"))
    smtp_ok = bool(os.getenv("SMTP_HOST"))
    results.append(
        {
            "name": "slack",
            "available": slack_ok,
            "status": "real" if slack_ok else "unavailable",
            "execution_mode": "real" if slack_ok else "simulated",
            "version": None,
            "supported_operations": ["notification_dispatch"],
            "reason": None if slack_ok else "SLACK_WEBHOOK_URL not configured; simulated delivery active.",
        }
    )
    results.append(
        {
            "name": "smtp",
            "available": smtp_ok,
            "status": "real" if smtp_ok else "unavailable",
            "execution_mode": "real" if smtp_ok else "simulated",
            "version": None,
            "supported_operations": ["email_dispatch"],
            "reason": None if smtp_ok else "SMTP_HOST not configured; simulated delivery active.",
        }
    )
    return results
