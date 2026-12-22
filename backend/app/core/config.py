from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: str = Field(min_length=32)
    jwt_expire_minutes: int = 1440
    magic_link_secret: str = Field(min_length=32)
    frontend_url: str = "http://localhost:5173"
    cors_origins: list[str] = ["http://localhost:5173"]
    divergence_threshold: float = 4.0
    strict_full_grid: bool = True
    retention_days: int = 365
    embedding_dim: int = 1536
    ai_confirmation_ttl_minutes: int = 15
    storage_dir: str = "/data/documents"
    aws_endpoint_url_s3: str | None = None
    aws_region: str | None = None
    aws_access_key_id: SecretStr | None = Field(default=None, repr=False)
    aws_secret_access_key: SecretStr | None = Field(default=None, repr=False)
    documents_bucket: str = "candidate-documents"
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_from: str = "recrutement@doxa.dz"

    # Calendly OAuth integration (PRD §9)
    calendly_client_id: str = ""
    calendly_client_secret: str = ""
    calendly_redirect_uri: str = "http://127.0.0.1:8000/api/v1/integrations/calendly/callback"
    calendly_webhook_signing_key: str = ""
    calendly_token_encryption_key: str = ""
    calendly_oauth_base_url: str = "https://auth.calendly.com"
    calendly_api_base_url: str = "https://api.calendly.com"
    calendly_oauth_state_ttl_minutes: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
