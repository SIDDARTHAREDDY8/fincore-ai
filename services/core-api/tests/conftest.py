"""
Test configuration for core-api.

Two test layers:
  Unit tests   — no DB, no network, test pure Python logic
  Integration  — hit the running Docker DB (localhost:5432/fincore_db)

Run unit tests only:  pytest -m unit
Run all tests:        pytest  (requires Docker stack to be up)
"""
import os
import uuid
import pytest

# ── Set env vars BEFORE any app module is imported ──────────────────────────
os.environ.setdefault("DATABASE_URL", "postgresql://fincore:fincore_secret@localhost:5432/fincore_db")
os.environ.setdefault("JWT_SECRET", "test_jwt_secret_for_testing_only_not_production")
os.environ.setdefault("PLAID_CLIENT_ID", "test_plaid_client_id")
os.environ.setdefault("PLAID_SECRET", "test_plaid_secret")
os.environ.setdefault("PLAID_ENV", "sandbox")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379")
os.environ.setdefault("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
os.environ.setdefault("GOOGLE_CLIENT_ID", "test_google_client_id")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test_google_client_secret")
os.environ.setdefault("ENVIRONMENT", "test")

# ── Patch the database engine to use NullPool for tests ─────────────────────
# NullPool disables connection pooling so every request gets a brand-new
# asyncpg connection that is fully closed after the request completes.
# This prevents the "another operation is in progress" error that occurs
# when asyncpg reuses a connection across tests sharing the same pool.
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
import app.database as _db_module

_test_db_url = os.environ["DATABASE_URL"].replace("postgresql://", "postgresql+asyncpg://")
_test_engine = create_async_engine(_test_db_url, poolclass=NullPool)
_db_module.engine = _test_engine
_db_module.AsyncSessionLocal = async_sessionmaker(
    _test_engine, class_=AsyncSession, expire_on_commit=False
)


def unique_email(prefix: str = "test") -> str:
    """Generate a collision-free test email for each test run."""
    return f"{prefix}_{uuid.uuid4().hex[:8]}@fincore-test.dev"
