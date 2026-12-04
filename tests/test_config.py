from app import config


def test_hosted_llm_without_key_is_not_used(monkeypatch):
    monkeypatch.setattr(config, "LLM_BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setattr(config, "LLM_MODEL", "llama-3.3-70b-versatile")
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    assert config.llm_enabled() is False
    monkeypatch.setattr(config, "LLM_API_KEY", "gsk_test")
    assert config.llm_enabled() is True


def test_local_ollama_needs_no_key(monkeypatch):
    monkeypatch.setattr(config, "LLM_BASE_URL", "http://ollama:11434/v1")
    monkeypatch.setattr(config, "LLM_MODEL", "llama3.1:8b")
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    assert config.llm_enabled() is True
