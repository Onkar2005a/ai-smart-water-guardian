"""Environment-based database settings; credentials never belong in source."""
import os

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    database_url: SecretStr
    database_name: str = "AIWaterGuardian"

    model_config = SettingsConfigDict(env_file=os.environ.get("AIWG_ENV_FILE", ".env"), env_file_encoding="utf-8", extra="ignore")


def get_settings() -> DatabaseSettings:
    return DatabaseSettings()
