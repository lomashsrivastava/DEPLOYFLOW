import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class CorrelationMiddleware(BaseHTTPMiddleware):
    """Propagates X-Correlation-ID and X-Trace-ID headers without logging sensitive payloads."""

    async def dispatch(self, request: Request, call_next):
        corr_id = request.headers.get("X-Correlation-ID") or uuid.uuid4().hex
        trace_id = request.headers.get("X-Trace-ID") or uuid.uuid4().hex
        request.state.correlation_id = corr_id
        request.state.trace_id = trace_id
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = corr_id
        response.headers["X-Trace-ID"] = trace_id
        return response
