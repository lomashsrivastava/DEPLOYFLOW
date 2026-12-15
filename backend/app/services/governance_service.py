import hashlib
import os
import secrets
import shutil
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.governance import (
    GovernancePolicy,
    GovernancePolicyDecision,
    OIDCProviderConfig,
    VaultSecretReference,
)
from app.models.identity import User
from app.schemas.governance_phase16 import (
    GovernanceEvaluateRequest,
    GovernancePolicyCreateRequest,
    OIDCCallbackVerifyRequest,
    OIDCProviderCreateRequest,
    VaultSecretRefCreateRequest,
)
from app.security.ssrf import SSRFValidationError, validate_outbound_url
from app.services.audit_service import record_audit_event

_OIDC_STATE_STORE: dict[str, dict[str, str]] = {}


def create_governance_policy(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: GovernancePolicyCreateRequest,
    actor: User,
    ip_address: str | None,
) -> GovernancePolicy:
    opa_available = shutil.which("opa") is not None
    pol = GovernancePolicy(
        organization_id=organization_id,
        name=payload.name.strip(),
        version=1,
        enforcement_mode=payload.enforcement_mode,
        adapter_mode="opa" if opa_available else "local",
        rego_source=payload.rego_source,
        rules_json=payload.rules_json,
        is_enabled=True,
    )
    db.add(pol)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Governance policy name already exists.")
    record_audit_event(
        db,
        action="governance.policy.created",
        resource_type="governance_policy",
        resource_id=str(pol.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"enforcement_mode": pol.enforcement_mode, "adapter_mode": pol.adapter_mode},
    )
    db.commit()
    db.refresh(pol)
    return pol


def list_governance_policies(db: Session, *, organization_id: uuid.UUID) -> list[GovernancePolicy]:
    return (
        db.query(GovernancePolicy)
        .filter(GovernancePolicy.organization_id == organization_id)
        .order_by(GovernancePolicy.created_at.desc())
        .all()
    )


def evaluate_governance_policy(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: GovernanceEvaluateRequest,
    actor: User,
    ip_address: str | None,
) -> GovernancePolicyDecision:
    pol = (
        db.query(GovernancePolicy)
        .filter(GovernancePolicy.id == payload.policy_id, GovernancePolicy.organization_id == organization_id)
        .first()
    )
    if pol is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Governance policy not found.")

    rules = pol.rules_json or {}
    ctx = payload.context or {}
    violations: list[str] = []

    if rules.get("prohibit_privileged") and ctx.get("privileged") is True:
        violations.append("Privileged containers are prohibited by governance policy.")
    if rules.get("require_digest_pinning") and "@sha256:" not in str(ctx.get("image_ref", "")):
        violations.append("Image reference must be pinned by immutable @sha256: digest.")
    approved_regs = rules.get("approved_registries") or []
    if approved_regs and ctx.get("registry") and ctx.get("registry") not in approved_regs:
        violations.append(f"Registry '{ctx.get('registry')}' is not in approved list {approved_regs}.")
    if rules.get("require_sbom_prod") and ctx.get("environment_type") == "production" and not ctx.get("has_sbom"):
        violations.append("Production releases require an attached SBOM.")
    if rules.get("require_provenance") and not ctx.get("has_provenance"):
        violations.append("Trusted artifact provenance is required.")
    if rules.get("require_resource_limits") and ctx.get("has_resource_limits") is False:
        violations.append("Container CPU/memory resource limits are required.")
    if rules.get("block_critical_vulns") and int(ctx.get("critical_vulns", 0)) > 0:
        violations.append("Critical vulnerabilities exceed governance threshold (0).")

    if not violations:
        decision = "allowed"
    elif pol.enforcement_mode == "block":
        decision = "blocked"
    elif pol.enforcement_mode == "warn":
        decision = "warned"
    else:
        decision = "allowed"

    dec = GovernancePolicyDecision(
        organization_id=organization_id,
        policy_id=pol.id,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        enforcement_mode=pol.enforcement_mode,
        decision=decision,
        adapter_mode=pol.adapter_mode,
        violations_json=violations,
    )
    db.add(dec)
    db.flush()
    record_audit_event(
        db,
        action="governance.policy.evaluated",
        resource_type="governance_policy_decision",
        resource_id=str(dec.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"decision": decision, "adapter_mode": pol.adapter_mode, "violations": len(violations)},
    )
    db.commit()
    db.refresh(dec)
    if decision == "blocked":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Governance policy blocked operation: {'; '.join(violations)}",
        )
    return dec


def list_policy_decisions(db: Session, *, organization_id: uuid.UUID) -> list[GovernancePolicyDecision]:
    return (
        db.query(GovernancePolicyDecision)
        .filter(GovernancePolicyDecision.organization_id == organization_id)
        .order_by(GovernancePolicyDecision.evaluated_at.desc())
        .limit(100)
        .all()
    )


def create_vault_reference(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: VaultSecretRefCreateRequest,
    actor: User,
    ip_address: str | None,
) -> VaultSecretReference:
    if ".." in payload.vault_path or payload.vault_path.startswith("/"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid Vault secret path.")
    ref = VaultSecretReference(
        organization_id=organization_id,
        name=payload.name.strip(),
        vault_path=payload.vault_path.strip(),
        kv_version=payload.kv_version,
        secret_version=1,
        auth_method=payload.auth_method,
        lease_seconds=payload.lease_seconds,
        status="active",
    )
    db.add(ref)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Vault reference name already exists.")
    record_audit_event(
        db,
        action="governance.vault_ref.created",
        resource_type="vault_secret_reference",
        resource_id=str(ref.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"vault_path": ref.vault_path},
    )
    db.commit()
    db.refresh(ref)
    return ref


def rotate_vault_reference(
    db: Session, *, organization_id: uuid.UUID, ref_id: uuid.UUID, actor: User, ip_address: str | None
) -> VaultSecretReference:
    ref = (
        db.query(VaultSecretReference)
        .filter(VaultSecretReference.id == ref_id, VaultSecretReference.organization_id == organization_id)
        .first()
    )
    if ref is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vault reference not found.")
    ref.secret_version += 1
    ref.status = "rotated"
    ref.last_accessed_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        action="governance.vault_ref.rotated",
        resource_type="vault_secret_reference",
        resource_id=str(ref.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"secret_version": ref.secret_version},
    )
    db.commit()
    db.refresh(ref)
    return ref


def list_vault_references(db: Session, *, organization_id: uuid.UUID) -> list[VaultSecretReference]:
    return (
        db.query(VaultSecretReference)
        .filter(VaultSecretReference.organization_id == organization_id)
        .order_by(VaultSecretReference.created_at.desc())
        .all()
    )


def create_oidc_provider(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: OIDCProviderCreateRequest,
    actor: User,
    ip_address: str | None,
) -> OIDCProviderConfig:
    try:
        validate_outbound_url(payload.issuer_url)
        validate_outbound_url(payload.discovery_url)
    except SSRFValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"SSRF check failed: {exc}") from exc

    cfg = OIDCProviderConfig(
        organization_id=organization_id,
        name=payload.name.strip(),
        issuer_url=payload.issuer_url.rstrip("/"),
        client_id=payload.client_id.strip(),
        audience=payload.audience.strip(),
        discovery_url=payload.discovery_url.strip(),
        default_role=payload.default_role,
        allow_owner_mapping=payload.allow_owner_mapping,
        is_enabled=True,
    )
    db.add(cfg)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="OIDC provider name already exists.")
    record_audit_event(
        db,
        action="governance.oidc.configured",
        resource_type="oidc_provider",
        resource_id=str(cfg.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"issuer_url": cfg.issuer_url, "default_role": cfg.default_role},
    )
    db.commit()
    db.refresh(cfg)
    return cfg


def list_oidc_providers(db: Session, *, organization_id: uuid.UUID) -> list[OIDCProviderConfig]:
    return (
        db.query(OIDCProviderConfig)
        .filter(OIDCProviderConfig.organization_id == organization_id)
        .order_by(OIDCProviderConfig.created_at.desc())
        .all()
    )


def start_oidc_auth(db: Session, *, organization_id: uuid.UUID, provider_id: uuid.UUID) -> dict[str, str]:
    cfg = (
        db.query(OIDCProviderConfig)
        .filter(OIDCProviderConfig.id == provider_id, OIDCProviderConfig.organization_id == organization_id)
        .first()
    )
    if cfg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OIDC provider not found.")
    state = secrets.token_urlsafe(24)
    nonce = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(32)
    challenge = hashlib.sha256(verifier.encode("utf-8")).hexdigest()
    _OIDC_STATE_STORE[state] = {
        "org_id": str(organization_id),
        "provider_id": str(cfg.id),
        "nonce": nonce,
        "issuer": cfg.issuer_url,
        "audience": cfg.audience,
    }
    return {
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "authorization_url": f"{cfg.issuer_url}/authorize?client_id={cfg.client_id}&state={state}&nonce={nonce}&code_challenge={challenge}&code_challenge_method=S256",
    }


def verify_oidc_callback(
    db: Session,
    *,
    organization_id: uuid.UUID,
    provider_id: uuid.UUID,
    payload: OIDCCallbackVerifyRequest,
    actor: User,
    ip_address: str | None,
) -> dict[str, Any]:
    stored = _OIDC_STATE_STORE.pop(payload.state, None)
    if stored is None or stored["org_id"] != str(organization_id) or stored["provider_id"] != str(provider_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired OIDC state.")
    if payload.nonce != stored["nonce"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OIDC nonce.")
    if payload.issuer.rstrip("/") != stored["issuer"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OIDC issuer mismatch.")
    if payload.audience != stored["audience"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OIDC audience mismatch.")

    cfg = (
        db.query(OIDCProviderConfig)
        .filter(OIDCProviderConfig.id == provider_id, OIDCProviderConfig.organization_id == organization_id)
        .first()
    )
    if cfg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OIDC provider not found.")

    if payload.requested_role == "owner" and not cfg.allow_owner_mapping:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="External OIDC provider cannot grant owner privileges without explicit allow_owner_mapping.",
        )

    record_audit_event(
        db,
        action="governance.oidc.verified",
        resource_type="oidc_provider",
        resource_id=str(cfg.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"subject": payload.subject, "mapped_role": payload.requested_role},
    )
    db.commit()
    return {
        "verified": True,
        "subject": payload.subject,
        "mapped_role": payload.requested_role,
        "execution_mode": "real" if os.getenv("VAULT_ADDR") else "local_validation",
    }
