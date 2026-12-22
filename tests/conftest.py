import os


os.environ["MOCK_BACKEND"] = "true"
os.environ.setdefault("LLM_API_KEY", "test-key")
os.environ.setdefault("LLM_MODEL", "test-llm")
os.environ.setdefault("EMBEDDING_MODEL", "test-embedding")
