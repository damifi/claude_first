from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env, resolved relative to this file so it works regardless of cwd.
ENV_FILE: Path = Path(__file__).resolve().parent.parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://app:app@127.0.0.1:5432/app"


@lru_cache
def get_settings() -> Settings:
    return Settings()
