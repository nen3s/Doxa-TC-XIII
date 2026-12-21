from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]  # racine du repo


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    backend_url: str = "http://localhost:8000"
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    ai_timeout_seconds: int = 20

    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_model: str = ""
    embedding_model: str = ""
    embedding_dim: int = 1536
    embedding_cache_path: Path = ROOT / "ai" / ".cache" / "embeddings.sqlite3"
    llm_base_url: str = "https://integrate.api.nvidia.com/v1"


settings = Settings()