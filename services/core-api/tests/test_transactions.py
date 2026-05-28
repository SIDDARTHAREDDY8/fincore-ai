"""
Integration tests for /transactions and /transactions/analytics endpoints.

Flow: register → login → seed demo data → query transactions.
Tests verify pagination, category filtering, and monthly analytics.
"""
import pytest
from httpx import AsyncClient, ASGITransport
from tests.conftest import unique_email
from app.main import app


async def _register_and_seed():
    """Helper: create a fresh user, login, seed 128 demo transactions, return (client, token, user_id)."""
    email = unique_email("txn")
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as c:
        # Register
        reg = await c.post("/auth/register", json={
            "email": email, "full_name": "Txn Test User", "password": "SecurePass123"
        })
        assert reg.status_code == 201
        user_id = reg.json()["id"]

        # Login
        login = await c.post("/auth/login", json={
            "email": email, "password": "SecurePass123"
        })
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Seed demo data
        seed = await c.post(f"/demo/seed?user_id={user_id}", headers=headers)
        assert seed.status_code == 200

    return email, token, user_id


# ─── Transaction list ──────────────────────────────────────────────────────

async def test_transaction_list_returns_paginated_results():
    email, token, user_id = await _register_and_seed()
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        res = await c.get("/transactions", headers=headers, params={"page": 1, "size": 20})

    assert res.status_code == 200
    body = res.json()
    assert "transactions" in body
    assert "total" in body
    assert body["total"] > 0
    assert len(body["transactions"]) <= 20
    assert body["page"] == 1


async def test_transaction_list_second_page_differs_from_first():
    email, token, user_id = await _register_and_seed()
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        page1 = await c.get("/transactions", headers=headers, params={"page": 1, "size": 10})
        page2 = await c.get("/transactions", headers=headers, params={"page": 2, "size": 10})

    ids_p1 = {t["id"] for t in page1.json()["transactions"]}
    ids_p2 = {t["id"] for t in page2.json()["transactions"]}
    # Pages must not overlap
    assert ids_p1.isdisjoint(ids_p2)


async def test_transaction_list_category_filter():
    email, token, user_id = await _register_and_seed()
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        res = await c.get("/transactions", headers=headers,
                          params={"category": "food_dining", "size": 50})

    assert res.status_code == 200
    txns = res.json()["transactions"]
    # Every returned transaction must be food_dining
    assert all(t["category"] == "food_dining" for t in txns)


async def test_transactions_require_auth():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        res = await c.get("/transactions")
    assert res.status_code == 401


async def test_transaction_fields_are_present():
    email, token, user_id = await _register_and_seed()
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        res = await c.get("/transactions", headers=headers, params={"size": 1})

    txn = res.json()["transactions"][0]
    required_fields = {"id", "amount", "category", "transaction_date", "description"}
    assert required_fields.issubset(set(txn.keys()))


# ─── Monthly analytics ──────────────────────────────────────────────────────

async def test_monthly_analytics_returns_category_breakdown():
    from datetime import date
    email, token, user_id = await _register_and_seed()
    headers = {"Authorization": f"Bearer {token}"}
    now = date.today()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        res = await c.get("/transactions/analytics/monthly", headers=headers,
                          params={"year": now.year, "month": now.month})

    assert res.status_code == 200
    body = res.json()
    assert "total_spent" in body
    assert "by_category" in body
    assert isinstance(body["by_category"], list)


async def test_monthly_analytics_percentages_sum_to_100():
    from datetime import date
    email, token, user_id = await _register_and_seed()
    headers = {"Authorization": f"Bearer {token}"}
    now = date.today()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        res = await c.get("/transactions/analytics/monthly", headers=headers,
                          params={"year": now.year, "month": now.month})

    cats = res.json()["by_category"]
    if cats:
        total_pct = sum(c["percentage"] for c in cats)
        # Allow for floating point rounding (within 1%)
        assert abs(total_pct - 100.0) < 1.5


async def test_monthly_analytics_requires_auth():
    from datetime import date
    now = date.today()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        res = await c.get("/transactions/analytics/monthly",
                          params={"year": now.year, "month": now.month})
    assert res.status_code == 401
