# DEPLOYFLOW — Image Verification & Cosign Provenance Guide

- **Sign**: `POST /api/v1/security/images/{image_id}/sign?org_id=<uuid>`
- **Verify**: `GET /api/v1/security/images/{image_id}/verify?org_id=<uuid>`
- **Provenance**: Records `image_digest`, `signer_identity`, `tool: "cosign"`, and `attestation_json` (`predicateType: "https://slsa.dev/provenance/v1"`). When local `cosign` CLI is not installed, `attestation_json.mode` is explicitly recorded as `"simulated_cosign_attestation"`.
