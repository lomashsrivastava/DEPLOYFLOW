import base64
from typing import Any

import httpx

from app.core.config import get_settings


class GHCRError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class GHCRClient:
    MANIFEST_ACCEPT = ", ".join(
        [
            "application/vnd.oci.image.index.v1+json",
            "application/vnd.oci.image.manifest.v1+json",
            "application/vnd.docker.distribution.manifest.list.v2+json",
            "application/vnd.docker.distribution.manifest.v2+json",
        ]
    )

    def __init__(self, timeout: float = 15.0) -> None:
        settings = get_settings()
        self.registry_url = settings.GHCR_REGISTRY_URL.rstrip("/")
        self.timeout = timeout

    def _get_registry_token(self, *, username: str, pat_or_token: str, scope: str) -> str:
        basic = base64.b64encode(f"{username}:{pat_or_token}".encode("utf-8")).decode("ascii")
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=False) as client:
                resp = client.get(
                    f"{self.registry_url}/token",
                    params={"service": "ghcr.io", "scope": scope},
                    headers={"Authorization": f"Basic {basic}"},
                )
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise GHCRError(503, f"GHCR token endpoint unreachable: {exc}") from exc

        if resp.status_code in (401, 403):
            raise GHCRError(resp.status_code, "GHCR authentication failed.")
        if resp.status_code == 429:
            raise GHCRError(429, "GHCR rate limit exceeded.")
        if resp.status_code >= 400:
            raise GHCRError(resp.status_code, f"GHCR token error ({resp.status_code}).")

        token = resp.json().get("token")
        if not token:
            raise GHCRError(502, "GHCR token response missing bearer token.")
        return token

    def validate_credentials(self, *, username: str, token: str) -> bool:
        bearer = self._get_registry_token(username=username, pat_or_token=token, scope="repository:user/ping:pull")
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=False) as client:
                resp = client.get(
                    f"{self.registry_url}/v2/",
                    headers={"Authorization": f"Bearer {bearer}"},
                )
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise GHCRError(503, f"GHCR ping failed: {exc}") from exc
        if resp.status_code in (401, 403):
            raise GHCRError(resp.status_code, "GHCR rejected registry credentials.")
        return resp.status_code == 200

    def get_manifest_digest(
        self, *, image_repo: str, reference: str, username: str, token: str
    ) -> dict[str, Any]:
        bearer = self._get_registry_token(
            username=username, pat_or_token=token, scope=f"repository:{image_repo}:pull"
        )
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=False) as client:
                resp = client.get(
                    f"{self.registry_url}/v2/{image_repo}/manifests/{reference}",
                    headers={"Authorization": f"Bearer {bearer}", "Accept": self.MANIFEST_ACCEPT},
                )
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise GHCRError(503, f"GHCR manifest request failed: {exc}") from exc
        if resp.status_code == 404:
            raise GHCRError(404, f"Manifest '{image_repo}:{reference}' not found in GHCR.")
        if resp.status_code in (401, 403):
            raise GHCRError(resp.status_code, "Unauthorized to read GHCR manifest.")
        if resp.status_code == 429:
            raise GHCRError(429, "GHCR rate limit exceeded.")
        if resp.status_code >= 400:
            raise GHCRError(resp.status_code, f"GHCR manifest error ({resp.status_code}).")
        digest = resp.headers.get("Docker-Content-Digest")
        if not digest or not digest.startswith("sha256:"):
            raise GHCRError(502, "GHCR manifest response missing Docker-Content-Digest header.")
        return {"digest": digest, "media_type": resp.headers.get("Content-Type"), "manifest": resp.json()}

    def list_tags(self, *, image_repo: str, username: str, token: str) -> list[str]:
        bearer = self._get_registry_token(
            username=username, pat_or_token=token, scope=f"repository:{image_repo}:pull"
        )
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=False) as client:
                resp = client.get(
                    f"{self.registry_url}/v2/{image_repo}/tags/list",
                    headers={"Authorization": f"Bearer {bearer}"},
                )
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise GHCRError(503, f"GHCR tags list failed: {exc}") from exc
        if resp.status_code >= 400:
            raise GHCRError(resp.status_code, f"GHCR tags list failed ({resp.status_code}).")
        return resp.json().get("tags") or []
