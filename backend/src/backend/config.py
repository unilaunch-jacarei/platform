import base64
from functools import lru_cache

from pydantic import Field, computed_field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SCREENSHOT_ENCRYPTION_KEY = "dW5pbGF1bmNoLWRldi1zY3JlZW5zaG90LWtleS0zMmI="
DEV_BADGE_SIGNING_KEY = "2kmMIUA0bRQzJ1oBsG0VedVg2JotQk9tmEFLXo2SKaM="


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = Field(
        default="development",
        validation_alias="ENVIRONMENT",
    )

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///platform.db",
        validation_alias="DATABASE_URL",
    )

    # HMAC Internal communication secret (between BFF and Backend)
    internal_secret: str = Field(
        default="change-me-in-production",
        validation_alias="INTERNAL_SECRET",
    )

    # Shared storage for rate limiting across backend replicas
    rate_limit_storage_uri: str = Field(
        default="memory://",
        validation_alias="RATE_LIMIT_STORAGE_URI",
    )
    metrics_token: str | None = Field(default=None, validation_alias="METRICS_TOKEN")
    lead_retention_days: int = Field(default=365, ge=1, validation_alias="LEAD_RETENTION_DAYS")

    # Imagens de perfil: variantes WebP servidas pela rota autenticada
    profile_image_dir: str = Field(
        default="var/imagens-de-perfil", validation_alias="PROFILE_IMAGE_DIR"
    )

    # Capturas de tela do Platform Companion
    screenshot_dir: str = Field(default="var/screenshots", validation_alias="SCREENSHOT_DIR")
    screenshot_encryption_key: str = Field(
        default=DEV_SCREENSHOT_ENCRYPTION_KEY,
        validation_alias="SCREENSHOT_ENCRYPTION_KEY",
    )
    screenshot_max_bytes: int = Field(
        default=8 * 1024 * 1024,
        ge=64 * 1024,
        le=32 * 1024 * 1024,
        validation_alias="SCREENSHOT_MAX_BYTES",
    )
    work_session_stale_seconds: int = Field(
        default=300,
        ge=60,
        le=3600,
        validation_alias="WORK_SESSION_STALE_SECONDS",
    )

    # Chave Ed25519 que assina os certificados de conquistas (badges)
    badge_signing_key: str = Field(
        default=DEV_BADGE_SIGNING_KEY,
        validation_alias="BADGE_SIGNING_KEY",
    )

    # JWT and Auth Settings
    jwt_secret: str = Field(
        default="platform-dev-super-secret-jwt-key-32chars!",
        validation_alias="JWT_SECRET",
    )
    jwt_lifetime_seconds: int = Field(
        default=60 * 60 * 24 * 7,  # 7 days
        validation_alias="JWT_LIFETIME_SECONDS",
    )

    # HTTP server binding
    bind_addr: str = Field(
        default="0.0.0.0:3000",
        validation_alias="BIND_ADDR",
    )

    # Public URLs
    public_app_url: str = Field(
        default="http://localhost:5173",
        validation_alias="PUBLIC_APP_URL",
    )

    # Entrega de e-mails transacionais
    smtp_host: str | None = Field(default=None, validation_alias="SMTP_HOST")
    smtp_port: int = Field(default=587, validation_alias="SMTP_PORT")
    smtp_username: str | None = Field(default=None, validation_alias="SMTP_USERNAME")
    smtp_password: str | None = Field(default=None, validation_alias="SMTP_PASSWORD")
    smtp_from_email: str | None = Field(default=None, validation_alias="SMTP_FROM_EMAIL")
    smtp_starttls: bool = Field(default=True, validation_alias="SMTP_STARTTLS")

    @field_validator("badge_signing_key")
    @classmethod
    def validate_badge_signing_key(cls, value: str) -> str:
        try:
            decoded = base64.b64decode(value, validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError("BADGE_SIGNING_KEY deve ser base64 válido") from exc
        if len(decoded) != 32:
            raise ValueError("BADGE_SIGNING_KEY deve codificar exatamente 32 bytes")
        return value

    @field_validator("screenshot_encryption_key")
    @classmethod
    def validate_screenshot_encryption_key(cls, value: str) -> str:
        try:
            decoded = base64.b64decode(value, validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError("SCREENSHOT_ENCRYPTION_KEY deve ser base64 válido") from exc
        if len(decoded) != 32:
            raise ValueError("SCREENSHOT_ENCRYPTION_KEY deve codificar exatamente 32 bytes")
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        environment = self.environment.lower()
        if environment in {"production", "staging"} and (
            not self.metrics_token or len(self.metrics_token) < 32
        ):
            raise ValueError("METRICS_TOKEN deve possuir no mínimo 32 caracteres no deploy")
        if environment in {"production", "staging"} and not self.async_database_url.startswith(
            "postgresql+"
        ):
            raise ValueError("DATABASE_URL deve apontar para PostgreSQL em staging e produção")
        if (
            environment in {"production", "staging"}
            and self.screenshot_encryption_key == DEV_SCREENSHOT_ENCRYPTION_KEY
        ):
            raise ValueError(
                "SCREENSHOT_ENCRYPTION_KEY deve ser uma chave própria em staging e produção"
            )
        if (
            environment in {"production", "staging"}
            and self.badge_signing_key == DEV_BADGE_SIGNING_KEY
        ):
            raise ValueError("BADGE_SIGNING_KEY deve ser uma chave própria em staging e produção")
        if environment == "production":
            if len(self.jwt_secret) < 32 or "dev" in self.jwt_secret.lower():
                msg = (
                    "Em produção, JWT_SECRET deve possuir no mínimo 32 caracteres seguros "
                    "e não utilizar o valor padrão!"
                )
                raise ValueError(msg)
            if len(self.internal_secret) < 32 or self.internal_secret == "change-me-in-production":
                raise ValueError(
                    "Em produção, INTERNAL_SECRET deve possuir no mínimo 32 caracteres"
                )
            if self.rate_limit_storage_uri == "memory://":
                raise ValueError(
                    "Em produção, RATE_LIMIT_STORAGE_URI deve usar storage compartilhado"
                )
            if not self.smtp_host or not self.smtp_from_email:
                raise ValueError("Em produção, SMTP_HOST e SMTP_FROM_EMAIL são obrigatórios")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def async_database_url(self) -> str:
        """Ensures SQLAlchemy 2.0 uses async psycopg driver for Postgres."""
        url = self.database_url
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and not url.startswith("postgresql+"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @field_validator("bind_addr")
    @classmethod
    def validate_bind_addr(cls, value: str) -> str:
        if ":" not in value:
            return value
        host, _, raw_port = value.rpartition(":")
        if not host:
            raise ValueError("BIND_ADDR deve incluir um host antes da porta")
        try:
            port = int(raw_port)
        except ValueError:
            raise ValueError("BIND_ADDR deve usar uma porta numérica") from None
        if not 1 <= port <= 65535:
            raise ValueError("BIND_ADDR deve usar uma porta entre 1 e 65535")
        return value

    @property
    def host(self) -> str:
        if ":" in self.bind_addr:
            return self.bind_addr.rsplit(":", 1)[0]
        return self.bind_addr

    @property
    def port(self) -> int:
        if ":" in self.bind_addr:
            return int(self.bind_addr.rsplit(":", 1)[1])
        return 3000


@lru_cache
def get_settings() -> Settings:
    return Settings()
