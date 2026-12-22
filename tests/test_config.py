from ai.app.config import Settings


def test_backend_defaults_to_real_mode(monkeypatch):
    monkeypatch.delenv("MOCK_BACKEND", raising=False)
    assert Settings(_env_file=None).mock_backend is False


def test_environment_example_keys_map_to_ai_settings(monkeypatch):
    monkeypatch.setenv("MOCK_BACKEND", "true")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.test/v1")
    settings = Settings(_env_file=None)
    assert settings.mock_backend is True
    assert settings.llm_base_url == "https://llm.example.test/v1"
