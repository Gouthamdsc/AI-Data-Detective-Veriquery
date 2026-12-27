"""Config loading tests (no network, no API key needed)."""
import json

import pytest

from veriquery.config import load_settings


def test_settings_default_to_recorded(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "recorded")
    s = load_settings()
    assert s.llm_provider == "recorded"
    assert "llm_api_key" in s.public_dict() and s.public_dict()["llm_api_key"] in {"set", "missing"}


def test_settings_reject_unknown_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "magic")
    with pytest.raises(ValueError):
        load_settings()


def test_paid_provider_needs_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "")
    with pytest.raises(ValueError):
        load_settings()


def test_api_key_never_in_public_dict(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "sk-secret-123")
    monkeypatch.setenv("LLM_MODEL", "some-model")
    assert "sk-secret-123" not in json.dumps(load_settings().public_dict())


