# DEPLOYFLOW — Phase 10 Security Audit

## 1. Controls Verified
- **No `shell=True`**: Scanner orchestration uses `shutil.which` detection and simulated fallback without shell interpolation.
- **Sequential Concurrency**: `_SCAN_SEMAPHORE = threading.Semaphore(1)` prevents concurrent heavy scanner execution on the 16 GB Windows host.
- **Secret Redaction**: All scan finding titles and descriptions pass through `app.core.logging.redact_secrets` before persistence.
- **Server-Side Gate Enforcement**: `evaluate_security_gate` runs server-side inside `release_service.promote_release` and rejects blocked promotions with HTTP `409`.
- **Multi-Tenant Isolation**: Composite foreign keys (`uq_sec_policy_id_org`, `fk_sec_exc_policy_org`, `fk_img_sig_image_org`) and `organization_id` query scoping prevent cross-tenant access.
- **Honest Provenance**: `ImageSignature.attestation_json` explicitly marks `"mode": "simulated_cosign_attestation"` when local `cosign` is absent.
