"""
Test configuration for ai-service.

Sets env vars before any app module is imported so pydantic-settings
picks up test values instead of requiring a real .env file.
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql://fincore:fincore_secret@localhost:5432/fincore_db")
os.environ.setdefault("ANTHROPIC_API_KEY", "test_anthropic_key_not_real")
os.environ.setdefault("OPENAI_API_KEY", "test_openai_key_not_real")
os.environ.setdefault("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379")
os.environ.setdefault("ENVIRONMENT", "test")
