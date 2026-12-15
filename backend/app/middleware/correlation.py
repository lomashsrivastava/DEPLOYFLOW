import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class CorrelationMiddleware(BaseHTTPMiddleware):
    """Propagates correlation/trace headers and enforces HTTP security headers."""

    def __init__(self, app, *, is_production: bool = False, trust_proxy_headers: bool = True) -> None:
        super().__init__(app)
        self.is_production = is_production
        self.trust_proxy_headers = trust_proxy_headers

    def _is_https_request(self, request: Request) -> bool:
        if request.url.scheme.lower() == "https":
            return True
        if self.trust_proxy_headers:
            forwarded_proto = request.headers.get("x-forwarded-proto", "")
            first_proto = forwarded_proto.split(",")[0].strip().lower()
            if first_proto == "https":
                return True
        return False

    async def dispatch(self, request: Request, call_next):
        corr_id = request.headers.get("X-Correlation-ID") or uuid.uuid4().hex
        trace_id = request.headers.get("X-Trace-ID") or uuid.uuid4().hex
        request.state.correlation_id = corr_id
        request.state.trace_id = trace_id
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = corr_id
        response.headers["X-Trace-ID"] = trace_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; object-src 'none'"
        if self.is_production and self._is_https_request(request):
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response
