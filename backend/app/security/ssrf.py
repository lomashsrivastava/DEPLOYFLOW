import ipaddress
import socket
from urllib.parse import urlparse

from app.core.config import get_settings


class SSRFValidationError(Exception):
    """Raised when a URL fails SSRF or allowlist validation."""


APPROVED_GITHUB_HOSTS = {"api.github.com", "github.com"}


def _is_disallowed_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_outbound_url(
    url: str,
    *,
    allowed_hosts: set[str] | None = None,
    allow_http_in_dev: bool = False,
) -> str:
    """Validate URL scheme, hostname, and resolved IP addresses to prevent SSRF & DNS rebinding."""
    settings = get_settings()
    parsed = urlparse(url.strip())

    if parsed.scheme not in ("https", "http"):
        raise SSRFValidationError("Unsupported URL scheme.")
    if parsed.scheme == "http" and not (allow_http_in_dev and settings.APP_ENV == "development"):
        raise SSRFValidationError("HTTPS is required for outbound URLs.")

    hostname = (parsed.hostname or "").lower()
    if not hostname:
        raise SSRFValidationError("URL hostname is missing.")

    if allowed_hosts is not None and hostname not in allowed_hosts:
        raise SSRFValidationError(f"Host '{hostname}' is not in the approved allowlist.")

    # Resolve DNS before connecting and reject private/loopback/link-local/reserved IPs
    try:
        addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise SSRFValidationError(f"Could not resolve host '{hostname}'.") from exc

    if not addr_info:
        raise SSRFValidationError(f"No DNS records resolved for '{hostname}'.")

    for _, _, _, _, sockaddr in addr_info:
        ip_str = sockaddr[0]
        if _is_disallowed_ip(ip_str):
            if settings.ALLOW_LOCAL_WEBHOOK_URLS and settings.APP_ENV == "development":
                continue
            raise SSRFValidationError(f"Resolved IP '{ip_str}' is in a restricted network range.")

    return url


def validate_webhook_destination_url(url: str) -> str:
    """Validate configured webhook callback URL against SSRF rules."""
    return validate_outbound_url(url, allowed_hosts=None, allow_http_in_dev=False)


def validate_safe_redirect_url(target_url: str, allowed_base_url: str) -> str:
    """Prevent open redirects by ensuring target_url shares scheme and netloc with allowed_base_url."""
    target = urlparse(target_url)
    base = urlparse(allowed_base_url)
    if target.scheme != base.scheme or target.netloc != base.netloc:
        raise SSRFValidationError("Redirect target is outside the allowed frontend origin.")
    return target_url
