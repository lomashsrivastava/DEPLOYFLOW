import shutil
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.identity import User
from app.models.operations import SecurityScan
from app.models.security_governance import ImageSignature
from app.models.supply_chain import ArtifactProvenance, ArtifactTrustDecision
from app.schemas.supply_chain_phase14 import ArtifactTrustEvaluateRequest, ProvenanceGenerateRequest
from app.services.audit_service import record_audit_event
from app.services.deployment_orchestration_service import _validate_immutable_image


def generate_provenance(
    db: Session,
    *,
    organization_id: uuid.UUID,
    image_id: uuid.UUID,
    payload: ProvenanceGenerateRequest,
    actor: User,
    ip_address: str | None,
) -> ArtifactProvenance:
    image = _validate_immutable_image(db, organization_id=organization_id, image_id=image_id)
    scans = (
        db.query(SecurityScan)
        .filter(SecurityScan.organization_id == organization_id, SecurityScan.image_id == image.id)
        .all()
    )
    scan_refs = [str(s.id) for s in scans]
    sbom_ref = image.sbom_artifact_path or ("inline-sbom" if image.sbom_json else None)
    cosign_real = shutil.which("cosign") is not None

    slsa_doc = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": image.canonical_ref or image.image_name, "digest": {"sha256": image.digest.replace("sha256:", "")}}],
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {
                "buildType": "https://deployflow.local/buildx/v1",
                "externalParameters": {
                    "repository": image.repository_name,
                    "commit_sha": image.commit_sha,
                    "dockerfile_path": image.dockerfile_path,
                    "platform": image.platform,
                },
            },
            "runDetails": {
                "builder": {"id": payload.builder_identity},
                "metadata": {
                    "invocationId": str(image.execution_id) if image.execution_id else str(image.id),
                    "startedOn": (image.started_at or image.created_at).isoformat(),
                    "finishedOn": (image.finished_at or datetime.now(timezone.utc)).isoformat(),
                },
            },
        },
    }

    existing = (
        db.query(ArtifactProvenance)
        .filter(ArtifactProvenance.organization_id == organization_id, ArtifactProvenance.image_id == image.id)
        .first()
    )
    if existing is None:
        prov = ArtifactProvenance(
            organization_id=organization_id,
            image_id=image.id,
            image_digest=image.digest,
            source_repository=image.repository_name,
            source_commit_sha=image.commit_sha,
            pipeline_execution_id=image.execution_id,
            builder_identity=payload.builder_identity,
            provenance_format="slsa-provenance-v1",
            slsa_level_claimed="SLSA_BUILD_L1" if cosign_real else "SLSA_SIMULATED",
            verification_status="verified" if cosign_real else "simulated",
            sbom_ref=sbom_ref,
            scan_refs_json=scan_refs,
            provenance_json=slsa_doc,
        )
        db.add(prov)
    else:
        prov = existing
        prov.provenance_json = slsa_doc
        prov.scan_refs_json = scan_refs
        prov.sbom_ref = sbom_ref
        prov.builder_identity = payload.builder_identity

    db.flush()
    record_audit_event(
        db,
        action="supply_chain.provenance.generated",
        resource_type="artifact_provenance",
        resource_id=str(prov.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"image_digest": image.digest, "slsa_level": prov.slsa_level_claimed},
    )
    db.commit()
    db.refresh(prov)
    return prov


def list_provenances(db: Session, *, organization_id: uuid.UUID) -> list[ArtifactProvenance]:
    return (
        db.query(ArtifactProvenance)
        .filter(ArtifactProvenance.organization_id == organization_id)
        .order_by(ArtifactProvenance.created_at.desc())
        .all()
    )


def evaluate_artifact_trust(
    db: Session,
    *,
    organization_id: uuid.UUID,
    image_id: uuid.UUID,
    payload: ArtifactTrustEvaluateRequest,
    actor: User,
    ip_address: str | None,
) -> ArtifactTrustDecision:
    image = _validate_immutable_image(db, organization_id=organization_id, image_id=image_id)
    reasons: list[str] = []

    sig = (
        db.query(ImageSignature)
        .filter(
            ImageSignature.organization_id == organization_id,
            ImageSignature.image_id == image.id,
            ImageSignature.verified.is_(True),
        )
        .order_by(ImageSignature.signed_at.desc())
        .first()
    )
    if sig is None:
        reasons.append("Missing verified image signature.")
    else:
        if sig.image_digest != image.digest:
            reasons.append("Signature digest mismatch.")
        if payload.expected_signer and sig.signer_identity != payload.expected_signer:
            reasons.append(f"Unexpected signer '{sig.signer_identity}' (expected '{payload.expected_signer}').")

    if payload.require_provenance:
        prov = (
            db.query(ArtifactProvenance)
            .filter(ArtifactProvenance.organization_id == organization_id, ArtifactProvenance.image_id == image.id)
            .first()
        )
        if prov is None:
            reasons.append("Missing SLSA provenance record.")
        elif prov.image_digest != image.digest:
            reasons.append("Provenance digest mismatch.")

    if payload.require_sbom and not (image.sbom_json or image.sbom_artifact_path):
        reasons.append("Missing SBOM attachment.")

    from app.services.devsecops_service import evaluate_security_gate

    gate = evaluate_security_gate(
        db,
        organization_id=organization_id,
        environment_id=payload.environment_id,
        image_id=image.id,
        actor=actor,
        ip_address=ip_address,
        raise_on_block=False,
    )
    if not gate["passed"]:
        reasons.extend(gate["reasons"])

    if not reasons:
        decision = "allowed"
    elif payload.enforcement_mode == "block":
        decision = "blocked"
    elif payload.enforcement_mode == "warn":
        decision = "warned"
    else:
        decision = "allowed"

    rec = ArtifactTrustDecision(
        organization_id=organization_id,
        image_id=image.id,
        image_digest=image.digest,
        enforcement_mode=payload.enforcement_mode,
        decision=decision,
        reasons_json=reasons,
    )
    db.add(rec)
    db.flush()
    record_audit_event(
        db,
        action="supply_chain.trust.evaluated",
        resource_type="artifact_trust_decision",
        resource_id=str(rec.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"decision": decision, "mode": payload.enforcement_mode},
    )
    db.commit()
    db.refresh(rec)

    if decision == "blocked":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Artifact trust blocked: {'; '.join(reasons)}",
        )
    return rec
