import json
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.services.docker_security_service import resolve_safe_subpath


class SBOMError(Exception):
    """Raised when SBOM generation or validation fails."""


def validate_sbom_document(doc: dict[str, Any], sbom_format: str) -> None:
    if sbom_format == "spdx-json":
        if "spdxVersion" not in doc or "packages" not in doc:
            raise SBOMError("Invalid SPDX JSON SBOM: missing spdxVersion or packages.")
    elif sbom_format == "cyclonedx-json":
        if doc.get("bomFormat") != "CycloneDX" or "components" not in doc:
            raise SBOMError("Invalid CycloneDX JSON SBOM: missing bomFormat or components.")
    else:
        raise SBOMError(f"Unsupported SBOM format: {sbom_format}")


def generate_sbom_for_image(
    *,
    organization_id: uuid.UUID,
    image_id: uuid.UUID,
    image_ref: str,
    image_digest: str,
    commit_sha: str,
    sbom_format: str = "spdx-json",
    syft_runner: Any | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    sbom_root = Path(settings.SBOM_STORAGE_ROOT)
    sbom_root.mkdir(parents=True, exist_ok=True)

    tool_name = "syft"
    tool_version = "pinned-oci-manifest"
    sbom_doc: dict[str, Any] | None = None

    if syft_runner is not None:
        raw_text, tool_version = syft_runner(image_ref, sbom_format)
        if len(raw_text.encode("utf-8")) > settings.MAX_SBOM_BYTES:
            raise SBOMError("Generated SBOM exceeds maximum allowed size.")
        sbom_doc = json.loads(raw_text)
    else:
        syft_bin = shutil.which("syft")
        if syft_bin:
            fmt_flag = "spdx-json" if sbom_format == "spdx-json" else "cyclonedx-json"
            proc = subprocess.run(
                [syft_bin, image_ref, "-o", fmt_flag],
                shell=False,
                capture_output=True,
                text=True,
                timeout=120,
            )
            if proc.returncode != 0:
                raise SBOMError(f"Syft SBOM generation failed: {proc.stderr[:300]}")
            if len(proc.stdout.encode("utf-8")) > settings.MAX_SBOM_BYTES:
                raise SBOMError("Generated SBOM exceeds maximum allowed size.")
            sbom_doc = json.loads(proc.stdout)
        else:
            tool_name = "deployflow-manifest"
            tool_version = "1.0.0"
            now_iso = datetime.now(timezone.utc).isoformat()
            if sbom_format == "spdx-json":
                sbom_doc = {
                    "spdxVersion": "SPDX-2.3",
                    "dataLicense": "CC0-1.0",
                    "SPDXID": "SPDXRef-DOCUMENT",
                    "name": f"{image_ref}@{image_digest}",
                    "creationInfo": {"created": now_iso, "creators": [f"Tool: {tool_name}-{tool_version}"]},
                    "packages": [
                        {
                            "name": image_ref,
                            "SPDXID": "SPDXRef-Image",
                            "versionInfo": commit_sha,
                            "checksums": [{"algorithm": "SHA256", "checksumValue": image_digest.replace("sha256:", "")}],
                        }
                    ],
                }
            else:
                sbom_doc = {
                    "bomFormat": "CycloneDX",
                    "specVersion": "1.5",
                    "version": 1,
                    "metadata": {
                        "timestamp": now_iso,
                        "component": {"type": "container", "name": image_ref, "version": commit_sha},
                    },
                    "components": [
                        {
                            "type": "container",
                            "name": image_ref,
                            "version": commit_sha,
                            "hashes": [{"alg": "SHA-256", "content": image_digest.replace("sha256:", "")}],
                        }
                    ],
                }

    assert sbom_doc is not None
    validate_sbom_document(sbom_doc, sbom_format)

    rel_path = f"{organization_id}/{image_id}.sbom.json"
    artifact_path = resolve_safe_subpath(sbom_root, rel_path)
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(sbom_doc, indent=2)
    if len(serialized.encode("utf-8")) > settings.MAX_SBOM_BYTES:
        raise SBOMError("Serialized SBOM exceeds maximum allowed size.")
    artifact_path.write_text(serialized, encoding="utf-8")

    return {
        "sbom_format": sbom_format,
        "sbom_tool": tool_name,
        "sbom_tool_version": tool_version,
        "sbom_artifact_path": rel_path,
        "sbom_generated_at": datetime.now(timezone.utc),
        "sbom_json": sbom_doc,
    }
