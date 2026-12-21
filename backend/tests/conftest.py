import pytest

from app.core.config import settings


@pytest.fixture(autouse=True)
def _pin_llm_provider(monkeypatch):
    """Les tests ne dépendent pas du fournisseur configuré dans backend/.env (Ollama, OpenRouter, Mistral...).
    Les tests qui ont besoin d'un fournisseur en ligne le fixent eux-mêmes."""
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "llm_batch_mode", "auto")