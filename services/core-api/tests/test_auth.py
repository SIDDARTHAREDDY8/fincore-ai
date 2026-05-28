import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_register_and_login():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Register
        res = await client.post("/auth/register", json={
            "email": "test@fincore.com",
            "full_name": "Test User",
            "password": "SecurePass123",
        })
        assert res.status_code == 201
        assert res.json()["email"] == "test@fincore.com"

        # Login
        res = await client.post("/auth/login", json={
            "email": "test@fincore.com",
            "password": "SecurePass123",
        })
        assert res.status_code == 200
        data = res.json()
        assert "access_token" in data
        assert "refresh_token" in data

        # Get me
        token = data["access_token"]
        res = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200
        assert res.json()["email"] == "test@fincore.com"


@pytest.mark.asyncio
async def test_register_duplicate_email():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        payload = {"email": "dup@fincore.com", "full_name": "Dup User", "password": "SecurePass123"}
        await client.post("/auth/register", json=payload)
        res = await client.post("/auth/register", json=payload)
        assert res.status_code == 409


@pytest.mark.asyncio
async def test_login_wrong_password():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post("/auth/register", json={
            "email": "wrong@fincore.com",
            "full_name": "Wrong Pass",
            "password": "SecurePass123",
        })
        res = await client.post("/auth/login", json={
            "email": "wrong@fincore.com",
            "password": "wrongpassword",
        })
        assert res.status_code == 401


@pytest.mark.asyncio
async def test_health_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"
