from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    app_name: str = "F1 AI Performance Optimization API"
    database_url: str = Field("postgresql+psycopg2://f1:f1@localhost:5432/f1_ai", alias="DATABASE_URL")
    fastf1_cache_dir: str = str(BASE_DIR / "data" / "fastf1_cache")
    raw_data_dir: str = str(BASE_DIR / "data" / "raw")
    processed_data_dir: str = str(BASE_DIR / "data" / "processed")
    model_dir: str = str(BASE_DIR / "data" / "models")
    cors_origins: list[str] = Field(["*"], alias="CORS_ORIGINS")


@lru_cache
def get_settings() -> Settings:
    return Settings()
