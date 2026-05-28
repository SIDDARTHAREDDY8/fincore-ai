import pytest
import os

os.environ.setdefault("DATABASE_URL", "postgresql://fincore:fincore_secret@localhost:5432/fincore_test")
os.environ.setdefault("JWT_SECRET", "test_jwt_secret_for_testing")
os.environ.setdefault("PLAID_CLIENT_ID", "test")
os.environ.setdefault("PLAID_SECRET", "test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379")
os.environ.setdefault("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
