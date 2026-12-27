from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings validated strictly from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "DineOS API"
    app_version: str = "0.1.0"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/dineos_dev"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_recycle: int = 1800

    redis_url: str = "redis://localhost:6379/0"

    # Strict CORS allowlist (comma-separated origins, never "*")
    cors_origins: str = "http://localhost:3000"

    # Authentication & JWT security
    jwt_secret_key: str = "dev-only-insecure-secret-change-in-production-dineos-2026"  # noqa: S105
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    refresh_cookie_name: str = "dineos_refresh_token"
    refresh_cookie_secure: bool = False
    password_reset_expire_minutes: int = 30
    max_failed_login_attempts: int = 5
    account_lockout_minutes: int = 15
    auth_rate_limit_per_minute: int = 20

    log_level: str = "INFO"
    log_json: bool = False

    # Optional Gemini Vision API key for AI menu photo scanning
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        return origins

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @field_validator("cors_origins")
    @classmethod
    def forbid_wildcard_cors(cls, value: str) -> str:
        origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        if "*" in origins:
            raise ValueError("Wildcard CORS origin '*' is prohibited. Specify explicit origins.")
        return value

    @model_validator(mode="after")
    def enforce_production_safety(self) -> "Settings":
        if self.is_production and self.debug:
            raise ValueError("DEBUG must be false when APP_ENV=production.")
        if self.is_production and self.database_url.startswith("sqlite"):
            raise ValueError("SQLite is not permitted in production.")
        if self.is_production and (
            "dev-only-insecure" in self.jwt_secret_key or len(self.jwt_secret_key) < 32
        ):
            raise ValueError(
                "JWT_SECRET_KEY must be a strong secret (min 32 chars) when APP_ENV=production."
            )
        if self.is_production and not self.refresh_cookie_secure:
            raise ValueError("REFRESH_COOKIE_SECURE must be true when APP_ENV=production.")
        return self


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance."""
    return Settings()


settings = get_settings()
