import os
from dotenv import load_dotenv

load_dotenv()
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://ai-gateway.etic-club.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "ai-grid/Qwen/Qwen4-35B-A3B")
MOCK = os.getenv("MOCK_BACKEND", "true").lower() == "true"
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8080")
JWT_SECRET = os.getenv("JWT_SECRET", "")
