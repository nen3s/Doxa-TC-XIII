from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: str = Field(min_length=32)
    jwt_expire_minutes: int = 1440
    magic_link_secret: str = Field(min_length=32)
    frontend_url: str = "http://localhost:3000"
    cors_origins: list[str] = ["http://localhost:3000"]
    divergence_threshold: float = 4.0
    strict_full_grid: bool = True
    retention_days: int = 365
    embedding_dim: int = 1536
    ai_confirmation_ttl_minutes: int = 15
    storage_dir: str = "/data/documents"
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_from: str = "recrutement@doxa.dz"


@lru_cache
def get_settings() -> Settings:
    return Settings()
