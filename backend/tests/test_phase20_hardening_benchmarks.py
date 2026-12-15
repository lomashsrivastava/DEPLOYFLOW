import time


_EXPECTED_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "strict-origin-when-cross-origin",
    "permissions-policy": "geolocation=(), microphone=(), camera=()",
    "content-security-policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'",
}


def _assert_security_headers(response):
    for key, val in _EXPECTED_HEADERS.items():
        assert response.headers.get(key) == val, f"Missing/mismatched {key}: {response.headers.get(key)}"
    assert "X-Correlation-ID" in response.headers
    assert "X-Trace-ID" in response.headers


def test_phase20_security_headers_across_response_types(client):
    # 1. Success & readiness
    r_health = client.get("/api/v1/health")
    assert r_health.status_code == 200
    _assert_security_headers(r_health)

    r_ready = client.get