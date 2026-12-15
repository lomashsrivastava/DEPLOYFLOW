from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from cryptography.fernet import Fernet
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DEV_JWT_SECRET = "dev_only_override_in_env_64_chars_minimum_length_required_here"
_DISALLOWED_JWT_FRAGMENTS = (
    "dev_only",
    "ci_only",
    "changeme",
    "change_me",
    "placeholder",
    "your_jwt",
    "example",
)


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    APP_NAME: str = "DEPLOYFLOW"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    ENABLE_API_DOCS: bool | None = None
    TRUST_PROXY_HEADERS: bool = True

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

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("DATABASE_URL must be a non-empty PostgreSQL connection URL.")
        raw = value.strip()
        parsed = urlsplit(raw)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL connection URL.")
        scheme = parsed.scheme.lower()
        if scheme in ("postgres", "postgresql"):
            return f"postgresql+psycopg://{raw.split('://', 1)[1]}"
        if scheme in ("postgresql+psycopg", "postgresql+psycopg_async"):
            return raw
        raise ValueError("DATABASE_URL must use a PostgreSQL scheme (postgres://, postgresql://, or postgresql+psycopg://).")

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.APP_ENV.strip().lower() != "production":
            return self
        jwt_key = (self.JWT_SECRET_KEY or "").strip()
        if not jwt_key or jwt_key == DEFAULT_DEV_JWT_SECRET:
            raise ValueError("JWT_SECRET_KEY must be explicitly configured with a non-default secret in production.")
        lower_jwt = jwt_key.lower()
        if len(jwt_key) < 32 or any(frag in lower_jwt for frag in _DISALLOWED_JWT_FRAGMENTS):
            raise ValueError("JWT_SECRET_KEY does not meet production strength requirements (min 32 chars, no placeholders).")
        keys = self.encryption_key_list
        if not keys:
            raise ValueError("ENCRYPTION_KEYS must be configured with at least one valid Fernet key in production.")
        for key in keys:
            try:
                Fernet(key.encode("utf-8"))
            except Exception as exc:
                raise ValueError("ENCRYPTION_KEYS contains an invalid Fernet key.") from exc
        return self

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    @property
    def api_docs_enabled(self) -> bool:
        if self.ENABLE_API_DOCS is not None:
            return self.ENABLE_API_DOCS
        return not self.is_production

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def encryption_key_list(self) -> list[str]:
        return [k.strip() for k in self.ENCRYPTION_KEYS.split(",") if k.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
