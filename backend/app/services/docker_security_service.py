import os
import re
from pathlib import Path

from app.core.config import get_settings

BASELINE_DOCKERIGNORE = """# DEPLOYFLOW Enforced Security Baseline
.env
.env.*
*.pem
*.key
*.p12
*.pfx
.git/
.git
id_rsa*
id_ed25519*
*secret*
*credential*
__pycache__/
node_modules/
"""

DANGEROUS_DOCKERFILE_PATTERNS = [
    (re.compile(r"/var/run/docker\.sock", re.IGNORECASE), "Docker socket references are prohibited in Dockerfiles."),
    (re.compile(r"--privileged", re.IGNORECASE), "Privileged flags are prohibited in Dockerfiles."),
    (re.compile(r"--network\s*=\s*host", re.IGNORECASE), "Host networking is prohibited in Dockerfiles."),
]


class BuildSecurityError(Exception):
    """Raised when build path, context, or Dockerfile violates security rules."""


def resolve_safe_subpath(workspace_root: Path, relative_path: str) -> Path:
    cleaned = relative_path.strip().replace("\\", "/")
    if cleaned.startswith("/") or ".." in Path(cleaned).parts:
        raise BuildSecurityError(f"Path traversal or absolute path is not allowed: '{relative_path}'.")

    root_resolved = workspace_root.resolve()
    candidate = (root_resolved / cleaned).resolve()
    if not candidate.is_relative_to(root_resolved):
        raise BuildSecurityError(f"Resolved path escapes workspace root: '{relative_path}'.")

    current = root_resolved
    for part in Path(cleaned).parts:
        if part in ("", "."):
            continue
        current = current / part
        if current.is_symlink():
            target = current.resolve()
            if not target.is_relative_to(root_resolved):
                raise BuildSecurityError(f"Symlink escape detected at '{current}'.")
    return candidate


def enforce_dockerignore_baseline(context_dir: Path) -> None:
    dockerignore_path = context_dir / ".dockerignore"
    existing = ""
    if dockerignore_path.exists():
        existing = dockerignore_path.read_text(encoding="utf-8", errors="replace")
    combined = BASELINE_DOCKERIGNORE + "\n" + existing
    dockerignore_path.write_text(combined, encoding="utf-8")


def validate_build_context_limits(context_dir: Path) -> tuple[int, int]:
    settings = get_settings()
    total_files = 0
    total_bytes = 0
    root_resolved = context_dir.resolve()

    for dirpath, _, filenames in os.walk(root_resolved, followlinks=False):
        for fname in filenames:
            fpath = Path(dirpath) / fname
            if fpath.is_symlink():
                target = fpath.resolve()
                if not target.is_relative_to(root_resolved):
                    raise BuildSecurityError(f"Symlink escape detected in build context: '{fpath.name}'.")
                continue
            total_files += 1
            if total_files > settings.MAX_BUILD_CONTEXT_FILES:
                raise BuildSecurityError(
                    f"Build context exceeds maximum file count ({settings.MAX_BUILD_CONTEXT_FILES})."
                )
            total_bytes += fpath.stat().st_size
            if total_bytes > settings.MAX_BUILD_CONTEXT_BYTES:
                raise BuildSecurityError(
                    f"Build context exceeds maximum size ({settings.MAX_BUILD_CONTEXT_BYTES} bytes)."
                )
    return total_files, total_bytes


def validate_dockerfile_content(
    content: str,
    *,
    dockerfile_path: str = "Dockerfile",
    context_path: str = ".",
    target_stage: str | None = None,
) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    stages: list[str] = []
    base_images: list[str] = []

    if ".." in Path(dockerfile_path.replace("\\", "/")).parts or dockerfile_path.startswith("/"):
        errors.append(f"Invalid Dockerfile path '{dockerfile_path}'.")
    if ".." in Path(context_path.replace("\\", "/")).parts or context_path.startswith("/"):
        errors.append(f"Invalid build context path '{context_path}'.")

    for pattern, msg in DANGEROUS_DOCKERFILE_PATTERNS:
        if pattern.search(content):
            errors.append(msg)

    for line in content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        upper = stripped.upper()
        if upper.startswith("FROM "):
            parts = stripped.split()
            if len(parts) >= 2:
                base_img = parts[1]
                base_images.append(base_img)
                if base_img.endswith(":latest") or ":" not in base_img:
                    warnings.append(f"Base image '{base_img}' uses mutable tag; prefer pinned version or digest.")
            if " AS " in upper:
                idx = [p.upper() for p in parts].index("AS")
                if idx + 1 < len(parts):
                    stages.append(parts[idx + 1])
        elif upper.startswith("ARG "):
            arg_decl = stripped[4:].strip().split("=")[0].strip()
            if any(sub in arg_decl.upper() for sub in ("SECRET", "PASSWORD", "TOKEN", "KEY")):
                warnings.append(f"ARG '{arg_decl}' looks sensitive; use BuildKit secrets instead of ARG.")

    if not base_images:
        errors.append("Dockerfile must contain at least one FROM instruction.")
    if target_stage and target_stage not in stages:
        errors.append(f"Target stage '{target_stage}' not found in Dockerfile stages {stages}.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stages": stages,
        "base_images": base_images,
    }


def make_immutable_sha_tag(commit_sha: str) -> str:
    cleaned = commit_sha.strip().lower()
    if not re.match(r"^[0-9a-f]{40}$", cleaned):
        raise BuildSecurityError("commit_sha must be a full 40-character hex Git SHA.")
    return f"sha-{cleaned}"
