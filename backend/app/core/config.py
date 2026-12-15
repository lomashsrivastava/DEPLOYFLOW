from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "DEPLOYFLOW"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = Field(
        default="postgresql+psycopg://deployflow:deployflow_dev_pass@127.0.0.1:5432/deployflow"
    )
    REDIS_URL: str = Field(default="redis://127.0.0.1:6379/0")

    JWT_SECRET_KEY: str = Field(default="dev_only_override_in_env_64_chars_minimum_length_required_here")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30

    ENCRYPTION_KEYS: str = Field(default="")
    CORS_ORIGINS: str = "http://127.0.0.1:5173,http://localhost:5173"
    AUTH_RATE_LIMIT_PER_MINUTE: int = 20
    FRONTEND_URL: str = "http://127.0.0.1:5173"

    # GitHub OAuth & Webhook Configuration (Phase 2)
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    GITHUB_OAUTH_CALLBACK_URL: str = "http://127.0.0.1:8000/api/v1/integrations/github/callback"
    GITHUB_WEBHOOK_CALLBACK_URL: str = ""
    GITHUB_API_BASE_URL: str = "https://api.github.com"
    GITHUB_OAUTH_BASE_URL: str = "https://github.com"
    GITHUB_OAUTH_STATE_TTL: int = 300
    GITHUB_HTTP_TIMEOUT: float = 15.0
    GITHUB_WEBHOOK_MAX_BODY_SIZE: int = 1048576  # 1 MiB
    ALLOW_LOCAL_WEBHOOK_URLS: bool = False

    # Phase 4 Build & Registry Configuration
    BUILD_WORKSPACE_ROOT: str = str(PROJECT_ROOT / "data" / "build_workspaces")
    SBOM_STORAGE_ROOT: str = str(PROJECT_ROOT / "data" / "sboms")
    GHCR_TOKEN: str = ""
    GHCR_PAT: str = ""
    GHCR_USERNAME: str = ""
    DOCKER_BUILD_TIMEOUT_SECONDS: int = 300
    MAX_SBOM_BYTES: int = 5 * 1024 * 1024
    MAX_BUILD_CONTEXT_FILES: int = 5000
    MAX_BUILD_CONTEXT_BYTES: int = 100 * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def encryption_key_list(self) -> list[str]:
        return [k.strip() for k in self.ENCRYPTION_KEYS.split(",") if k.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
