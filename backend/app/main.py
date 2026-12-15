import logging
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.middleware.correlation import CorrelationMiddleware

configure_logging()
logger = logging.getLogger("deployflow.api")


def create_app(app_settings: Settings | None = None) -> FastAPI:
    active_settings = app_settings or get_settings()
    active_settings.validate_production_security()

    docs_enabled = active_settings.api_docs_enabled
    application = FastAPI(
        title=active_settings.APP_NAME,
        version="0.1.0",
        openapi_url=f"{active_settings.API_V1_PREFIX}/openapi.json" if docs_enabled else None,
        docs_url=f"{active_settings.API_V1_PREFIX}/docs" if docs_enabled else None,
        redoc_url=f"{active_settings.API_V1_PREFIX}/redoc" if docs_enabled else None,
    )

    application.add_middleware(
        CorrelationMiddleware,
        is_production=active_settings.is_production,
        trust_proxy_headers=active_settings.TRUST_PROXY_HEADERS,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal server error occurred."},
        )

    application.include_router(api_router, prefix=active_settings.API_V1_PREFIX)
    return application


settings = get_settings()
app = create_app(settings)
