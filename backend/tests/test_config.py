import pytest
from pydantic import ValidationError

from backend.config import Settings, get_settings


def test_settings_defaults(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("JWT_SECRET", raising=False)
    settings = Settings(_env_file=None)
    assert settings.environment == "development"
    assert settings.async_database_url == "sqlite+aiosqlite:///platform.db"
    assert settings.port == 3000
    assert settings.host == "0.0.0.0"
    assert settings.jwt_lifetime_seconds > 0


def test_settings_custom_bind_addr():
    settings = Settings(_env_file=None, BIND_ADDR="127.0.0.1:8080")
    assert settings.host == "127.0.0.1"
    assert settings.port == 8080

    settings_no_port = Settings(_env_file=None, BIND_ADDR="127.0.0.1")
    assert settings_no_port.host == "127.0.0.1"
    assert settings_no_port.port == 3000

    with pytest.raises(ValidationError, match="BIND_ADDR"):
        Settings(_env_file=None, BIND_ADDR="0.0.0.0:invalid")

    with pytest.raises(ValidationError, match="BIND_ADDR"):
        Settings(_env_file=None, BIND_ADDR="0.0.0.0:70000")

    with pytest.raises(ValidationError, match="BIND_ADDR"):
        Settings(_env_file=None, BIND_ADDR=":8080")


def test_async_database_url_conversions():
    s1 = Settings(_env_file=None, DATABASE_URL="postgres://user:pass@localhost:5432/db")
    assert s1.async_database_url == "postgresql+psycopg://user:pass@localhost:5432/db"

    s2 = Settings(_env_file=None, DATABASE_URL="postgresql://user:pass@localhost:5432/db")
    assert s2.async_database_url == "postgresql+psycopg://user:pass@localhost:5432/db"

    s3 = Settings(_env_file=None, DATABASE_URL="sqlite+aiosqlite:///test.db")
    assert s3.async_database_url == "sqlite+aiosqlite:///test.db"


def test_production_secret_validation():
    # Production with dev secret must fail
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            JWT_SECRET="platform-dev-super-secret-jwt-key-32chars!",
        )

    # Production with short secret must fail
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            JWT_SECRET="short-secret-key",
        )

    # Production with strong valid secret must succeed
    valid_settings = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL="postgresql://user:password@database:5432/platform",
        JWT_SECRET="super-strong-production-entropy-key-64-bytes-long-random-string!",
        INTERNAL_SECRET="super-strong-internal-entropy-key-64-bytes-long-random-string!",
        RATE_LIMIT_STORAGE_URI="redis://redis:6379/0",
        METRICS_TOKEN="super-strong-metrics-token-64-bytes-long-random-string!",
        SMTP_HOST="smtp.example.com",
        SMTP_FROM_EMAIL="contato@example.com",
        SCREENSHOT_ENCRYPTION_KEY="cHJvZC1zY3JlZW5zaG90LWtleS0zMi1ieXRlcy1sb24=",
        BADGE_SIGNING_KEY="cHJvZC1iYWRnZS1zaWduaW5nLWtleS0zMi1ieXRlcyE=",
    )
    assert valid_settings.environment == "production"

    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings(
            _env_file=None,
            ENVIRONMENT="staging",
            DATABASE_URL="sqlite+aiosqlite:///staging.db",
            METRICS_TOKEN="super-strong-metrics-token-64-bytes-long-random-string!",
        )

    with pytest.raises(ValidationError, match="METRICS_TOKEN"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            JWT_SECRET="super-strong-production-entropy-key-64-bytes-long-random-string!",
            INTERNAL_SECRET="super-strong-internal-entropy-key-64-bytes-long-random-string!",
            RATE_LIMIT_STORAGE_URI="redis://redis:6379/0",
            SMTP_HOST="smtp.example.com",
            SMTP_FROM_EMAIL="contato@example.com",
        )

    with pytest.raises(ValidationError, match="METRICS_TOKEN"):
        Settings(_env_file=None, ENVIRONMENT="staging")

    with pytest.raises(ValidationError, match="INTERNAL_SECRET"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql://user:password@database:5432/platform",
            JWT_SECRET="super-strong-production-entropy-key-64-bytes-long-random-string!",
            INTERNAL_SECRET="change-me-in-production",
            RATE_LIMIT_STORAGE_URI="redis://redis:6379/0",
            METRICS_TOKEN="super-strong-metrics-token-64-bytes-long-random-string!",
            SMTP_HOST="smtp.example.com",
            SMTP_FROM_EMAIL="contato@example.com",
            SCREENSHOT_ENCRYPTION_KEY="cHJvZC1zY3JlZW5zaG90LWtleS0zMi1ieXRlcy1sb24=",
            BADGE_SIGNING_KEY="cHJvZC1iYWRnZS1zaWduaW5nLWtleS0zMi1ieXRlcyE=",
        )

    with pytest.raises(ValidationError, match="RATE_LIMIT_STORAGE_URI"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql://user:password@database:5432/platform",
            JWT_SECRET="super-strong-production-entropy-key-64-bytes-long-random-string!",
            INTERNAL_SECRET="super-strong-internal-entropy-key-64-bytes-long-random-string!",
            RATE_LIMIT_STORAGE_URI="memory://",
            METRICS_TOKEN="super-strong-metrics-token-64-bytes-long-random-string!",
            SMTP_HOST="smtp.example.com",
            SMTP_FROM_EMAIL="contato@example.com",
            SCREENSHOT_ENCRYPTION_KEY="cHJvZC1zY3JlZW5zaG90LWtleS0zMi1ieXRlcy1sb24=",
            BADGE_SIGNING_KEY="cHJvZC1iYWRnZS1zaWduaW5nLWtleS0zMi1ieXRlcyE=",
        )

    with pytest.raises(ValidationError, match="SMTP_HOST e SMTP_FROM_EMAIL"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql://user:password@database:5432/platform",
            JWT_SECRET="super-strong-production-entropy-key-64-bytes-long-random-string!",
            INTERNAL_SECRET="super-strong-internal-entropy-key-64-bytes-long-random-string!",
            RATE_LIMIT_STORAGE_URI="redis://redis:6379/0",
            METRICS_TOKEN="super-strong-metrics-token-64-bytes-long-random-string!",
            SMTP_HOST="",
            SMTP_FROM_EMAIL="",
            SCREENSHOT_ENCRYPTION_KEY="cHJvZC1zY3JlZW5zaG90LWtleS0zMi1ieXRlcy1sb24=",
            BADGE_SIGNING_KEY="cHJvZC1iYWRnZS1zaWduaW5nLWtleS0zMi1ieXRlcyE=",
        )


def test_get_settings():
    s = get_settings()
    assert isinstance(s, Settings)


def test_screenshot_settings_validation():
    settings = Settings(_env_file=None)
    assert settings.screenshot_dir == "var/screenshots"
    assert settings.screenshot_max_bytes >= 64 * 1024
    assert settings.work_session_stale_seconds >= 60

    with pytest.raises(ValidationError, match="SCREENSHOT_ENCRYPTION_KEY"):
        Settings(_env_file=None, SCREENSHOT_ENCRYPTION_KEY="not-base64")

    with pytest.raises(ValidationError, match="SCREENSHOT_ENCRYPTION_KEY"):
        Settings(_env_file=None, SCREENSHOT_ENCRYPTION_KEY="c2hvcnQ=")

    with pytest.raises(ValidationError, match="SCREENSHOT_ENCRYPTION_KEY"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql://user:password@database:5432/platform",
            JWT_SECRET="super-strong-production-entropy-key-64-bytes-long-random-string!",
            INTERNAL_SECRET="super-strong-internal-entropy-key-64-bytes-long-random-string!",
            RATE_LIMIT_STORAGE_URI="redis://redis:6379/0",
            METRICS_TOKEN="super-strong-metrics-token-64-bytes-long-random-string!",
            SMTP_HOST="smtp.example.com",
            SMTP_FROM_EMAIL="contato@example.com",
        )
