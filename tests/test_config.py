import pytest

from src.orbit import config


def test_credential_precedence(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('GEMINI_API_KEY="local-test"\n')
    monkeypatch.setattr(config, "ENV_FILE", env)
    monkeypatch.setenv("API_KEY", "alias-test")
    monkeypatch.setenv("GEMINI_API_KEY", "env-test")
    assert config.api_key() == "env-test"
    monkeypatch.delenv("GEMINI_API_KEY")
    assert config.api_key() == "alias-test"
    monkeypatch.delenv("API_KEY")
    assert config.api_key() == "local-test"


def test_missing_key(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / ".env")
    for name in ("GEMINI_API_KEY", "API_KEY"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(SystemExit, match="Missing GEMINI_API_KEY"):
        config.api_key()
