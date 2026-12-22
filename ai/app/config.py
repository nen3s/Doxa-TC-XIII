from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]  # racine du repo


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            ROOT / ".env",
            ROOT / "ai" / ".env",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    backend_url: str = "http://localhost:8000"
    cors_origins: list[str] = ["http://localhost:5173"]
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    ai_timeout_seconds: int = 20
    # Un modèle qui raisonne avant de répondre dépasse facilement 20 s.
    llm_timeout_seconds: int = 60
    mock_backend: bool = False

    llm_api_key: str = ""
    llm_base_url: str = "https://ai-gateway.etic-club.com/v1"
    llm_model: str = ""
    embedding_model: str = ""
    embedding_dim: int = 1536
    # Distance cosinus au-delà de laquelle un passage est hors sujet (calibré pour local-hash).
    rag_max_distance: float = 0.9
    embedding_cache_path: Path = ROOT / "ai" / ".cache" / "embeddings.sqlite3"
    hitl_state_path: Path = ROOT / "ai" / ".cache" / "hitl_actions.json"
    hitl_action_ttl_seconds: int = 3600


settings = Settings()

# Compatibility aliases used by Agent B's existing API and graph.
LLM_API_KEY = settings.llm_api_key
LLM_BASE_URL = settings.llm_base_url
LLM_MODEL = settings.llm_model
MOCK = settings.mock_backend
BACKEND_URL = settings.backend_url
JWT_SECRET = settings.jwt_secret
