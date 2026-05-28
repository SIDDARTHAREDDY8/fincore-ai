"""
Unit tests for app/services/auth_service.py

These are pure unit tests — no database, no network, no Docker required.
They test the cryptographic and JWT functions that are the security
foundation of the entire platform.
"""
import time
import pytest
from unittest.mock import AsyncMock, MagicMock

# conftest sets env vars before import
from app.services.auth_service import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
)


# ─── Password hashing ──────────────────────────────────────────────────────

class TestPasswordHashing:
    def test_hash_is_not_plaintext(self):
        hashed = hash_password("MySecret123")
        assert hashed != "MySecret123"

    def test_hash_starts_with_bcrypt_prefix(self):
        hashed = hash_password("MySecret123")
        # bcrypt hashes always start with $2b$
        assert hashed.startswith("$2b$")

    def test_same_password_produces_different_hashes(self):
        """bcrypt uses a random salt — two hashes of the same password differ."""
        h1 = hash_password("SamePassword1")
        h2 = hash_password("SamePassword1")
        assert h1 != h2

    def test_verify_correct_password_returns_true(self):
        hashed = hash_password("CorrectHorseBattery9")
        assert verify_password("CorrectHorseBattery9", hashed) is True

    def test_verify_wrong_password_returns_false(self):
        hashed = hash_password("CorrectHorseBattery9")
        assert verify_password("WrongPassword999", hashed) is False

    def test_verify_empty_password_returns_false(self):
        hashed = hash_password("NotEmpty1")
        assert verify_password("", hashed) is False

    def test_google_oauth_sentinel_cannot_be_verified(self):
        """Google OAuth users have a sentinel password that should never verify."""
        sentinel = "GOOGLE_OAUTH_NO_PASSWORD"
        # verify_password should not raise — it returns False
        result = verify_password("anything", sentinel)
        assert result is False


# ─── JWT tokens ────────────────────────────────────────────────────────────

class TestJWTTokens:
    def test_access_token_is_string(self):
        token = create_access_token("user-uuid-123")
        assert isinstance(token, str)
        assert len(token) > 20

    def test_decode_access_token_returns_user_id(self):
        user_id = "abc-123-def-456"
        token = create_access_token(user_id)
        result = decode_token(token)
        assert result == user_id

    def test_decode_refresh_token_returns_user_id(self):
        user_id = "refresh-user-789"
        token = create_refresh_token(user_id)
        result = decode_token(token)
        assert result == user_id

    def test_tampered_token_returns_none(self):
        token = create_access_token("some-user")
        tampered = token[:-4] + "XXXX"
        assert decode_token(tampered) is None

    def test_garbage_string_returns_none(self):
        assert decode_token("not.a.jwt") is None

    def test_empty_string_returns_none(self):
        assert decode_token("") is None

    def test_tokens_for_different_users_differ(self):
        """Two different users must get different tokens."""
        t1 = create_access_token("user-alice")
        t2 = create_access_token("user-bob")
        assert t1 != t2
        # And they decode to their respective user IDs
        assert decode_token(t1) == "user-alice"
        assert decode_token(t2) == "user-bob"
