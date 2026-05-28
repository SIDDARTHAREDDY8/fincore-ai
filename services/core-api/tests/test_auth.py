"""
Integration tests for /auth endpoints.

Requires the Docker stack to be running (postgres + redis).
Uses unique email addresses per test so runs are independent.
"""
import pytest
from httpx import AsyncClient, ASGITransport
from tests.conftest import unique_email
from app.main import app


@pytest.fixture
async def client():
    """Fresh AsyncClient for each test — avoids asyncpg connection reuse errors."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


# ─── Health ────────────────────────────────────────────────────────────────

async def test_health_endpoint(client):
    res = await client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "core-api"


# ─── Registration ──────────────────────────────────────────────────────────

async def test_register_returns_201_with_user_fields(client):
    email = unique_email("register")
    res = await client.post("/auth/register", json={
        "email": email,
        "full_name": "Test Register",
        "password": "SecurePass123",
    })
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == email
    assert "id" in body
    assert "hashed_password" not in body   # never leak password hash


async def test_register_duplicate_email_returns_409(client):
    email = unique_email("dup")
    payload = {"email": email, "full_name": "Dup User", "password": "SecurePass123"}
    await client.post("/auth/register", json=payload)
    res = await client.post("/auth/register", json=payload)
    assert res.status_code == 409


async def test_register_invalid_email_returns_422(client):
    res = await client.post("/auth/register", json={
        "email": "not-an-email",
        "full_name": "Bad Email",
        "password": "SecurePass123",
    })
    assert res.status_code == 422


# ─── Login ─────────────────────────────────────────────────────────────────

async def test_login_returns_jwt_tokens(client):
    email = unique_email("login")
    await client.post("/auth/register", json={
        "email": email, "full_name": "Login User", "password": "SecurePass123"
    })
    res = await client.post("/auth/login", json={
        "email": email, "password": "SecurePass123"
    })
    assert res.status_code == 200
    body = res.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["token_type"] == "bearer"


async def test_login_wrong_password_returns_401(client):
    email = unique_email("wrongpw")
    await client.post("/auth/register", json={
        "email": email, "full_name": "Wrong PW", "password": "SecurePass123"
    })
    res = await client.post("/auth/login", json={
        "email": email, "password": "totallyWrong999"
    })
    assert res.status_code == 401


async def test_login_unknown_email_returns_401(client):
    res = await client.post("/auth/login", json={
        "email": "nobody@nowhere.dev",
        "password": "DoesNotMatter1",
    })
    assert res.status_code == 401


# ─── /auth/me ──────────────────────────────────────────────────────────────

async def test_me_returns_current_user(client):
    email = unique_email("me")
    await client.post("/auth/register", json={
        "email": email, "full_name": "Me User", "password": "SecurePass123"
    })
    login_res = await client.post("/auth/login", json={
        "email": email, "password": "SecurePass123"
    })
    token = login_res.json()["access_token"]
    res = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == email
    assert "id" in body


async def test_me_without_token_returns_401(client):
    res = await client.get("/auth/me")
    assert res.status_code == 401


async def test_me_with_invalid_token_returns_401(client):
    res = await client.get("/auth/me",
                           headers={"Authorization": "Bearer garbage.token.here"})
    assert res.status_code == 401
