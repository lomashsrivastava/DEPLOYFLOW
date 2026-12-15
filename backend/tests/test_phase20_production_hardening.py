import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.config import DEFAULT_DEV_JWT_SECRET, Settings
from app.main import create_app


def _valid_fernet() -> str:
    return Fernet.generate_key().decode("utf-8")


def _valid_prod_kwargs(**overrides) -> dict:
    base = {
        "_env_file": None,
        "APP_ENV": "production",
        "JWT_SECRET_KEY": "x" * 64,
        "ENCRYPTION_KEYS": _valid_fernet(),
        "DATABASE_URL": "postgresql+psycopg://deployflow:strongpass@db.internal:5432/deployflow",
    }
    base.update(overrides)
    return base


def test_production_rejects_default_missing_and_placeholder_jwt_secrets():
    with pytest.raises(ValueError) as exc_default:
        Settings(**_valid_prod_kwargs(JWT_SECRET_KEY=DEFAULT_DEV_JWT_SECRET))
    assert DEFAULT_DEV_JWT_SECRET not in str(exc_default.value)

    for bad in ("", "   ", "short_secret", "my_changeme_secret_value_with_32_characters_long"):
        with pytest.raises(ValueError) as exc:
            Settings(**_valid_prod_kwargs(JWT_SECRET_KEY=bad))
        if bad.strip():
            assert bad.strip() not in str(exc.value)


def test_production_rejects_missing_and_invalid_encryption_keys():
    with pytest.raises(ValueError):
        Settings(**_valid_prod_kwargs(ENCRYPTION_KEYS=""))

    bad_key = "not-a-valid-fernet-key-secret"
    with pytest.raises(ValueError) as exc:
        Settings(**_valid_prod_kwargs(ENCRYPTION_KEYS=bad_key))
    assert bad_key not in str(exc.value)


def test_valid_production_and_development_settings_accepted():
    prod = Settings(**_valid_prod_kwargs())
    assert prod.is_production is True
    assert prod.api_docs_enabled is False

    dev = Settings(_env_file=None, APP_ENV="development")
    assert dev.is_production is False
    assert dev.api_docs_enabled is True


def test_production_disables_api_docs_by_default_with_explicit_override():
    prod_app = create_app(Settings(**_valid_prod_kwargs()))
    prod_client = TestClient(prod_app)
    assert prod_client.get("/api/v1/openapi.json").status_code == 404
    assert prod_client.get("/api/v1/docs").status_code == 404
    assert prod_client.get("/api/v1/redoc").status_code == 404

    override_app = create_app(Settings(**_valid_prod_kwargs(ENABLE_API_DOCS=True)))
    override_client = TestClient(override_app)
    assert override_client.get("/api/v1/openapi.json").status_code == 200
    assert override_client.get("/api/v1/docs").status_code == 200


def test_security_headers_and_conditional_hsts():
    prod_app = create_app(Settings(**_valid_prod_kwargs()))
    prod_client = TestClient(prod_app)

    http_res = prod_client.get("/api/v1/health")
    assert http_res.headers["X-Content-Type-Options"] == "nosniff"
    assert http_res.headers["X-Frame-Options"] == "DENY"
    assert http_res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "Strict-Transport-Security" not in http_res.headers

    https_res = prod_client.get("/api/v1/health", headers={"X-Forwarded-Proto": "https"})
    hsts = https_res.headers.get("Strict-Transport-Security", "")
    assert hsts == "max-age=31536000"
    assert "includeSubDomains" not in hsts
    assert "preload" not in hsts

    untrusted_app = create_app(Settings(**_valid_prod_kwargs(TRUST_PROXY_HEADERS=False)))
    untrusted_res = TestClient(untrusted_app).get("/api/v1/health", headers={"X-Forwarded-Proto": "https"})
    assert "Strict-Transport-Security" not in untrusted_res.headers


def test_database_url_normalization_and_secret_safe_validation():
    s1 = Settings(
        _env_file=None,
        DATABASE_URL="postgres://df_user:p%40ss%231@dpg-123.render.com:5432/deployflow_db?sslmode=require",
    )
    assert s1.DATABASE_URL == (
        "postgresql+psycopg://df_user:p%40ss%231@dpg-123.render.com:5432/deployflow_db?sslmode=require"
    )

    s2 = Settings(_env_file=None, DATABASE_URL="postgresql://u:p@host:5432/db?sslmode=require")
    assert s2.DATABASE_URL == "postgresql+psycopg://u:p@host:5432/db?sslmode=require"

    s3 = Settings(_env_file=None, DATABASE_URL="postgresql+psycopg://u:p@host:5432/db")
    assert s3.DATABASE_URL == "postgresql+psycopg://u:p@host:5432/db"

    for bad_url in ("", "not-a-url", "mysql://user:secret_pw@host:3306/db"):
        with pytest.raises(ValueError) as exc:
            Settings(_env_file=None, DATABASE_URL=bad_url)
        assert "secret_pw" not in str(exc.value)
