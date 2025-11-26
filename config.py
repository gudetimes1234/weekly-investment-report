"""Configuration settings for the startup intelligence platform."""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Supabase
    supabase_url: str
    supabase_key: str
    supabase_service_role_key: str | None = None

    # Ollama
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"

    # Embedding model
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dimension: int = 384

    # Slack
    slack_webhook_url: str | None = None

    # Optional API keys
    crunchbase_api_key: str | None = None
    linkedin_api_key: str | None = None

    # Scraper settings
    scraper_min_delay: float = 2.0
    scraper_max_delay: float = 5.0
    scraper_max_retries: int = 3

    # LLM settings
    llm_max_concurrent: int = 3
    llm_rate_limit_delay: float = 1.0

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
