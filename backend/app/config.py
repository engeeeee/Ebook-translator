"""Application configuration."""
from pydantic_settings import BaseSettings
from functools import lru_cache
from pathlib import Path
from enum import Enum


class LLMProvider(str, Enum):
    """Supported LLM providers."""
    OPENAI = "openai"
    GEMINI = "gemini"


class Settings(BaseSettings):
    """Application settings loaded from environment."""
    
    # Application
    app_name: str = "Ebook Translator"
    debug: bool = False
    
    # Database
    database_url: str = "sqlite:///./ebook_translator.db"
    
    # Storage
    upload_dir: Path = Path("./uploads")
    export_dir: Path = Path("./exports")
    
    # Celery/Redis
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/0"
    
    # LLM Provider
    llm_provider: LLMProvider = LLMProvider.GEMINI  # Default to Gemini
    
    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4-turbo-preview"
    
    # Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3-flash-preview"  # Gemini 3 Flash Preview
    
    # Gemini 3 Flash Rate Limits
    gemini_rpm: int = 5           # Requests per minute
    gemini_tpm: int = 250000      # Tokens per minute (250K)
    gemini_rpd: int = 20          # Requests per day
    
    # Translation
    max_tokens_per_request: int = 4000
    translation_timeout: int = 120
    max_retries: int = 3
    
    # Cost estimation (per 1K tokens)
    input_token_cost: float = 0.01
    output_token_cost: float = 0.03

    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
