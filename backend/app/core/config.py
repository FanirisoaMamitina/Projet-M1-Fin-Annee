from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    app_name: str = "CvScan"
    ollama_enabled: bool = True
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_timeout: int = 240
    ollama_num_ctx: int = 4096
    ollama_name_timeout: int = 60  # extraction du nom à l'import (repli IA) : délai court
    # Fournisseur du modele de langage : "ollama" (local) ou "openrouter" (en ligne).
    # OLLAMA_ENABLED reste l'interrupteur general du LLM, quel que soit le fournisseur.
    llm_provider: str = "ollama"
    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemma-4-26b-a4b-it:free"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_timeout: int = 90
    openrouter_name_timeout: int = 30
    openrouter_min_interval: float = 3.2  # secondes entre deux appels : reste sous 20 requetes/minute (limite des modeles gratuits)
    openrouter_max_retries: int = 2  # nouvelles tentatives apres une erreur 429 courte
    openrouter_max_tokens: int = 3000
    openrouter_reasoning_effort: str = "none"  # "none" coupe le mode reflexion ; vide = ne pas envoyer le parametre
    # Fournisseur generique compatible OpenAI (Mistral, Groq, Gemini...) : LLM_PROVIDER=openai
    llm_api_key: str = ""
    llm_base_url: str = ""  # ex. https://api.mistral.ai/v1
    llm_model: str = ""  # ex. mistral-small-latest
    llm_timeout: int = 90
    llm_min_interval: float = 2.0  # secondes entre deux appels (30 requetes/min -> 2.0 ; 15/min -> 4.2 ; 60/min -> 1.1)
    llm_max_tokens: int = 3000
    llm_reasoning_effort: str = ""  # vide = parametre non envoye (certains fournisseurs le refusent)
    # Analyse : "auto" = un seul appel par CV pour toutes les exigences avec un LLM en ligne, un appel par exigence avec Ollama ;
    # "on" = toujours groupe ; "off" = toujours un appel par exigence.
    llm_batch_mode: str = "auto"
    spacy_enabled: bool = True
    embeddings_enabled: bool = True
    embedding_device: str = "cpu"
    database_url: str = "sqlite:///./cv_match.db"
    frontend_origin: str = "http://localhost:3000"
    upload_dir: str = "./uploads"
    max_upload_size_mb: int = 10
    @property
    def upload_path(self) -> Path:
        return Path(self.upload_dir).expanduser().resolve()

@lru_cache
def get_settings() -> Settings:
    return Settings()
settings = get_settings()