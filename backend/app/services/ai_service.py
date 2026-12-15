import os
import re
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.models.ai_intelligence import AIAnalysisRecord
from app.models.deployment import ContainerImage, Deployment, RollbackRecord
from app.models.identity import User
from app.models.observability import ObservabilityLog
from app.models.operations import SecurityScan
from app.schemas.ai_phase18 import (
    DeploymentRiskAssessRequest,
    IncidentSummaryRequest,
    PipelineFailureAnalyzeRequest,
)
from app.services.audit_service import record_audit_event
from app.services.environment_service import get_environment

_CLASSIFICATION_RULES = (
    (re.compile(r"ModuleNotFoundError|npm ERR!|pip|Could not find a version", re.I), "dependency_failure", "Verify lockfiles and pinned package versions."),
    (re.compile(r"401|403|Unauthorized|invalid token|authentication", re.I), "authentication_failure", "Check scoped credentials and token expiry."),
    (re.compile(r"AssertionError|pytest|vitest|FAILURES", re.I), "test_failure", "Inspect failing test assertions and recent commit diff."),
    (re.compile(r"OOM|OutOfMemory|MemoryError|Killed", re.I), "resource_exhaustion", "Increase memory limits or reduce worker concurrency."),
    (re.compile(r"ConnectionRefused|timed out|ETIMEDOUT|DNS", re.I), "network_failure", "Verify upstream service health and SSRF/egress rules."),
    (re.compile(r"Security gate blocked|policy", re.I), "security_policy_rejection", "Resolve critical CVEs or attach required image signature."),
)


def get_ai_providers_status() -> list[dict[str, Any]]:
    return [
        {
            "provider": "openai",
            "available": bool(os.getenv("OPENAI_API_KEY")),
            "status": "configured" if os.getenv("OPENAI_API_KEY") else "unavailable",
        },
        {
            "provider": "gemini",
            "available": bool(os.getenv("GEMINI_API_KEY")),
            "status": "configured" if os.getenv("GEMINI_API_KEY") else "unavailable",
        },
        {
            "provider": "ollama",
            "available": bool(os.getenv("OLLAMA_BASE_URL")),
            "status": "configured" if os.getenv("OLLAMA_BASE_URL") else "unavailable",
        },
    ]


def analyze_pipeline_failure(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: PipelineFailureAnalyzeRequest,
    actor: User,
    ip_address: str | None,
) -> AIAnalysisRecord:
    # Treat log_text as untrusted input; redact secrets and bound snippet
    sanitized = redact_secrets(payload.log_text[:10000])
    category = "build_failure"
    remediation = "Inspect compiler/build step output and environment configuration."
    matched_lines: list[str] = []

    for pattern, cat, rem in _CLASSIFICATION_RULES:
        m = pattern.search(sanitized)
        if m:
            category = cat
            remediation = rem
            matched_lines = [
                line[:200] for line in sanitized.splitlines() if pattern.search(line)
            ][:3]
            break

    rec = AIAnalysisRecord(
        organization_id=organization_id,
        analysis_type="pipeline_failure",
        provider="deterministic",
        execution_mode="deterministic_fallback",
        category=category,
        risk_score=None,
        confidence_pct=82.0 if matched_lines else 45.0,
        summary=f"Classified as {category}. Suggested remediation: {remediation}",
        evidence_json={
            "untrusted_input_sanitized": True,
            "matched_evidence_lines": matched_lines,
            "execution_id": str(payload.execution_id) if payload.execution_id else None,
        },
        created_by=actor.id,
    )
    db.add(rec)
    db.flush()
    record_audit_event(
        db,
        action="ai.pipeline_failure.analyzed",
        resource_type="ai_analysis_record",
        resource_id=str(rec.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"category": category},
    )
    db.commit()
    db.refresh(rec)
    return rec


def assess_deployment_risk(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: DeploymentRiskAssessRequest,
    actor: User,
    ip_address: str | None,
) -> AIAnalysisRecord:
    env = get_environment(db, organization_id=organization_id, environment_id=payload.environment_id)
    missing_signals: list[str] = []
    score = 10.0 if env.env_type != "production" else 30.0

    recent_failures = (
        db.query(Deployment)
        .filter(
            Deployment.organization_id == organization_id,
            Deployment.environment_id == env.id,
            Deployment.status.in_(["failed", "partially_succeeded"]),
        )
        .count()
    )
    recent_rollbacks = (
        db.query(RollbackRecord)
        .filter(RollbackRecord.organization_id == organization_id, RollbackRecord.environment_id == env.id)
        .count()
    )
    score += min(30.0, recent_failures * 10.0) + min(20.0, recent_rollbacks * 10.0)

    if payload.changed_files_count is None:
        missing_signals.append("changed_files_count")
        score += 10.0  # Missing data never silently becomes a safe score
    else:
        score += min(15.0, payload.changed_files_count * 0.5)

    critical_vulns = 0
    if payload.image_id is None:
        missing_signals.append("image_id")
        score += 15.0
    else:
        img = (
            db.query(ContainerImage)
            .filter(ContainerImage.id == payload.image_id, ContainerImage.organization_id == organization_id)
            .first()
        )
        if img is None:
            missing_signals.append("image_record")
            score += 15.0
        else:
            if not (img.sbom_json or img.sbom_artifact_path):
                missing_signals.append("sbom")
                score += 10.0
            scans = (
                db.query(SecurityScan)
                .filter(SecurityScan.organization_id == organization_id, SecurityScan.image_id == img.id)
                .all()
            )
            if not scans:
                missing_signals.append("security_scans")
                score += 15.0
            else:
                critical_vulns = sum(s.critical_count for s in scans)
                score += min(30.0, critical_vulns * 15.0)

    score = min(100.0, round(score, 1))
    confidence = max(25.0, round(100.0 - len(missing_signals) * 15.0, 1))
    rec = AIAnalysisRecord(
        organization_id=organization_id,
        analysis_type="deployment_risk",
        provider="deterministic",
        execution_mode="deterministic_fallback",
        category="high_risk" if score >= 60.0 else ("medium_risk" if score >= 30.0 else "low_risk"),
        risk_score=score,
        confidence_pct=confidence,
        summary=f"Risk score {score}/100 (confidence {confidence}%, missing signals: {len(missing_signals)}).",
        evidence_json={
            "calculation_version": "v1.0",
            "environment_type": env.env_type,
            "recent_failures": recent_failures,
            "recent_rollbacks": recent_rollbacks,
            "critical_vulns": critical_vulns,
            "missing_signals": missing_signals,
        },
        created_by=actor.id,
    )
    db.add(rec)
    db.flush()
    record_audit_event(
        db,
        action="ai.deployment_risk.assessed",
        resource_type="ai_analysis_record",
        resource_id=str(rec.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"risk_score": score, "confidence_pct": confidence},
    )
    db.commit()
    db.refresh(rec)
    return rec


def detect_log_anomalies(db: Session, *, organization_id: uuid.UUID, actor: User, ip_address: str | None) -> AIAnalysisRecord:
    logs = (
        db.query(ObservabilityLog)
        .filter(ObservabilityLog.organization_id == organization_id)
        .order_by(ObservabilityLog.created_at.desc())
        .limit(200)
        .all()
    )
    total = len(logs)
    errors = sum(1 for lg in logs if lg.severity == "error")
    err_rate = round((errors / total) * 100.0, 2) if total > 0 else 0.0
    anomaly = total >= 5 and err_rate >= 25.0

    rec = AIAnalysisRecord(
        organization_id=organization_id,
        analysis_type="log_anomaly",
        provider="deterministic",
        execution_mode="deterministic_fallback",
        category="anomaly_detected" if anomaly else "normal",
        risk_score=err_rate,
        confidence_pct=90.0 if total >= 10 else 40.0,
        summary=f"Observed {errors}/{total} error logs ({err_rate}%).",
        evidence_json={"sample_size": total, "error_count": errors, "error_rate_pct": err_rate, "anomaly": anomaly},
        created_by=actor.id,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def generate_incident_summary(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: IncidentSummaryRequest,
    actor: User,
    ip_address: str | None,
) -> AIAnalysisRecord:
    sanitized_symptoms = redact_secrets(payload.symptoms)
    rec = AIAnalysisRecord(
        organization_id=organization_id,
        analysis_type="incident_summary",
        provider="deterministic",
        execution_mode="deterministic_fallback",
        category="incident",
        risk_score=None,
        confidence_pct=75.0,
        summary=f"Incident '{payload.title}': {sanitized_symptoms[:240]}",
        evidence_json={
            "verified_facts": {"deployment_id": str(payload.deployment_id) if payload.deployment_id else None},
            "ai_generated_conclusions": ["Review recent deployment logs and rollback if error rate persists."],
        },
        created_by=actor.id,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def list_analyses(db: Session, *, organization_id: uuid.UUID) -> list[AIAnalysisRecord]:
    return (
        db.query(AIAnalysisRecord)
        .filter(AIAnalysisRecord.organization_id == organization_id)
        .order_by(AIAnalysisRecord.created_at.desc())
        .limit(50)
        .all()
    )
