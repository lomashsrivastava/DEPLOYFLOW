import random
import time
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings
from app.security.ssrf import APPROVED_GITHUB_HOSTS, validate_outbound_url


class GitHubAPIError(Exception):
    """Structured error from GitHub REST or OAuth APIs."""

    def __init__(self, status_code: int, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.retryable = retryable


class GitHubClient:
    """Bounded-retry, SSRF-safe GitHub REST & OAuth client."""

    MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MiB

    def __init__(self, timeout: float | None = None, max_retries: int = 2) -> None:
        settings = get_settings()
        self.api_base = settings.GITHUB_API_BASE_URL.rstrip("/")
        self.oauth_base = settings.GITHUB_OAUTH_BASE_URL.rstrip("/")
        self.timeout = timeout or settings.GITHUB_HTTP_TIMEOUT
        self.max_retries = max_retries

        # Validate configured base URLs against approved hosts unless overridden in dev/test
        api_host = (urlparse(self.api_base).hostname or "").lower()
        if api_host in APPROVED_GITHUB_HOSTS:
            validate_outbound_url(self.api_base, allowed_hosts=APPROVED_GITHUB_HOSTS)

    def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
    ) -> httpx.Response:
        attempt = 0
        while True:
            try:
                with httpx.Client(
                    timeout=self.timeout,
                    follow_redirects=False,
                ) as client:
                    response = client.request(
                        method,
                        url,
                        headers=headers,
                        params=params,
                        json=json_body,
                        data=data,
                    )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                if attempt < self.max_retries:
                    attempt += 1
                    time.sleep(min(2.0, (0.25 * (2**attempt)) + random.uniform(0, 0.1)))
                    continue
                raise GitHubAPIError(503, f"GitHub network error: {exc}", retryable=True) from exc

            if len(response.content) > self.MAX_RESPONSE_BYTES:
                raise GitHubAPIError(502, "GitHub response exceeded maximum allowed size.")

            # Rate-limit / 5xx bounded retry
            if response.status_code in (429, 500, 502, 503, 504):
                if attempt < self.max_retries:
                    attempt += 1
                    retry_after = response.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else (0.3 * (2**attempt))
                    time.sleep(min(delay, 2.0))
                    continue
                raise GitHubAPIError(
                    response.status_code,
                    "GitHub API temporarily unavailable or rate-limited.",
                    retryable=True,
                )

            if response.status_code == 401:
                raise GitHubAPIError(401, "GitHub credentials are invalid or expired.")
            if response.status_code == 403:
                remaining = response.headers.get("X-RateLimit-Remaining")
                if remaining == "0":
                    raise GitHubAPIError(429, "GitHub API rate limit exceeded.", retryable=True)
                raise GitHubAPIError(403, "Insufficient GitHub permissions for this resource.")
            if response.status_code == 404:
                raise GitHubAPIError(404, "GitHub resource not found or inaccessible.")
            if response.status_code in (409, 422):
                raise GitHubAPIError(response.status_code, f"GitHub validation error ({response.status_code}).")
            if response.status_code >= 400:
                raise GitHubAPIError(response.status_code, f"GitHub API error ({response.status_code}).")

            return response

    def exchange_oauth_code(
        self,
        *,
        client_id: str,
        client_secret: str,
        code: str,
        redirect_uri: str,
        code_verifier: str,
    ) -> dict[str, Any]:
        resp = self._request(
            "POST",
            f"{self.oauth_base}/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
                "code_verifier": code_verifier,
            },
        )
        payload = resp.json()
        if "error" in payload or not payload.get("access_token"):
            raise GitHubAPIError(400, payload.get("error_description") or "GitHub OAuth token exchange failed.")
        return payload

    def get_authenticated_user(self, access_token: str) -> dict[str, Any]:
        resp = self._request(
            "GET",
            f"{self.api_base}/user",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        data = resp.json()
        if not isinstance(data, dict) or not data.get("id") or not data.get("login"):
            raise GitHubAPIError(502, "Invalid GitHub user identity response.")
        return data

    def list_repositories(
        self,
        access_token: str,
        *,
        page: int = 1,
        per_page: int = 50,
    ) -> list[dict[str, Any]]:
        resp = self._request(
            "GET",
            f"{self.api_base}/user/repos",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            params={
                "affiliation": "owner,collaborator,organization_member",
                "sort": "pushed",
                "direction": "desc",
                "page": page,
                "per_page": per_page,
            },
        )
        data = resp.json()
        if not isinstance(data, list):
            raise GitHubAPIError(502, "Unexpected GitHub repository list response.")
        return data

    def create_repository_webhook(
        self,
        access_token: str,
        *,
        full_name: str,
        callback_url: str,
        webhook_secret: str,
        events: list[str] | None = None,
    ) -> dict[str, Any]:
        resp = self._request(
            "POST",
            f"{self.api_base}/repos/{full_name}/hooks",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            json_body={
                "name": "web",
                "active": True,
                "events": events or ["push", "pull_request", "create", "delete", "repository"],
                "config": {
                    "url": callback_url,
                    "content_type": "json",
                    "secret": webhook_secret,
                    "insecure_ssl": "0",
                },
            },
        )
        return resp.json()

    def delete_repository_webhook(
        self,
        access_token: str,
        *,
        full_name: str,
        webhook_id: int,
    ) -> None:
        self._request(
            "DELETE",
            f"{self.api_base}/repos/{full_name}/hooks/{webhook_id}",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
