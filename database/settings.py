"""Environment-based database settings; credentials never belong in source."""
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    database_url: SecretStr
    database_name: str = "AIWaterGuardian"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


def get_settings() -> DatabaseSettings:
    return DatabaseSettings()
