from functools import lru_cache
import os
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Keep real credentials outside the project tree (the workspace may be OneDrive-synced).
    model_config = SettingsConfigDict(env_file=os.environ.get("AIWG_ENV_FILE", ".env"), env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "AI Smart Water Guardian API"
    api_prefix: str = "/api/v1"
    database_url: SecretStr
    jwt_secret_key: SecretStr
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "ai-water-guardian"
    jwt_audience: str = "ai-water-guardian-api"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7
    cors_origins: str = "http://localhost:5173"
    cookie_secure: bool = True
    access_cookie_name: str = "aiwg_access"
    refresh_cookie_name: str = "aiwg_refresh"
    csrf_cookie_name: str = "aiwg_csrf"
    ml_model_dir: str = "ml/artifacts"
    ml_experimental_enabled: bool = False
    max_payload_bytes: int = 256_000
    online_window_seconds: int = 300

    @field_validator("jwt_secret_key")
    @classmethod
    def require_strong_jwt_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret.encode("utf-8")) < 32 or secret.startswith("generate-and-store"):
            raise ValueError("JWT_SECRET_KEY must be a generated secret of at least 32 bytes")
        return value

    @field_validator("jwt_algorithm")
    @classmethod
    def pin_supported_algorithm(cls, value: str) -> str:
        if value != "HS256":
            raise ValueError("Only HS256 is currently supported")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        if not origins or "*" in origins:
            raise ValueError("CORS_ORIGINS must be an explicit comma-separated origin allowlist")
        for origin in origins:
            parsed = urlsplit(origin)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
                raise ValueError(f"Invalid CORS origin: {origin}")
        return ",".join(origins)

    @model_validator(mode="after")
    def validate_token_lifetimes(self) -> "Settings":
        if self.access_token_ttl_minutes < 1 or self.access_token_ttl_minutes > 60:
            raise ValueError("ACCESS_TOKEN_TTL_MINUTES must be between 1 and 60")
        if self.refresh_token_ttl_days < 1 or self.refresh_token_ttl_days > 30:
            raise ValueError("REFRESH_TOKEN_TTL_DAYS must be between 1 and 30")
        if self.online_window_seconds < 30 or self.online_window_seconds > 3600:
            raise ValueError("ONLINE_WINDOW_SECONDS must be between 30 and 3600")
        if self.app_env.casefold() in {"prod", "production"} and not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true in production")
        if self.max_payload_bytes < 1024 or self.max_payload_bytes > 5_000_000:
            raise ValueError("MAX_PAYLOAD_BYTES must be between 1024 and 5000000")
        return self

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def ml_model_path(self) -> Path:
        path = Path(self.ml_model_dir)
        return path if path.is_absolute() else Path(__file__).resolve().parents[3] / path


@lru_cache
def get_settings() -> Settings:
    return Settings()
