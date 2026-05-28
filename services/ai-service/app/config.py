from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    app_name: str = "FinCore AI — AI Service"
    environment: str = "development"

    database_url: str
    redis_url: str = "redis://localhost:6379"
    kafka_bootstrap_servers: str = "localhost:9092"

    anthropic_api_key: str
    openai_api_key: str

    # RAG settings
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    rag_top_k: int = 10

    # LLM settings
    claude_model: str = "claude-sonnet-4-6"
    max_tokens: int = 4096

    class Config:
        env_file = ".env"


@lru_cache
def get_settings() -> Settings:
    return Settings()
