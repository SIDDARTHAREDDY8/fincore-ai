import pytest
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
async def test_budget_monitor_no_alerts():
    from app.agents.budget_monitor import budget_monitor_graph

    initial_state = {
        "user_id": "test-user",
        "spending_data": [
            {"category": "food_dining", "total": 200.0, "count": 10},
            {"category": "entertainment", "total": 50.0, "count": 3},
        ],
        "alerts": [],
        "report": "",
    }

    with patch("app.agents.budget_monitor.llm") as mock_llm:
        mock_llm.ainvoke = AsyncMock(return_value=type("R", (), {"content": "Great spending habits!"})())
        result = await budget_monitor_graph.ainvoke(initial_state)

    assert result["alerts"] == []
    assert "Great spending habits" in result["report"]


@pytest.mark.asyncio
async def test_budget_monitor_with_alerts():
    from app.agents.budget_monitor import budget_monitor_graph

    initial_state = {
        "user_id": "test-user",
        "spending_data": [
            {"category": "food_dining", "total": 900.0, "count": 30},
        ],
        "alerts": [],
        "report": "",
    }

    with patch("app.agents.budget_monitor.llm") as mock_llm:
        mock_llm.ainvoke = AsyncMock(return_value=type("R", (), {"content": "You exceeded food budget."})())
        result = await budget_monitor_graph.ainvoke(initial_state)

    assert len(result["alerts"]) == 1
    assert result["alerts"][0]["category"] == "food_dining"
    assert result["alerts"][0]["pct_over"] == 50.0
    assert result["alerts"][0]["severity"] == "medium"


@pytest.mark.asyncio
async def test_budget_threshold_high_severity():
    from app.agents.budget_monitor import check_thresholds_node

    state = {
        "user_id": "test-user",
        "spending_data": [{"category": "food_dining", "total": 1200.0, "count": 40}],
        "alerts": [],
        "report": "",
    }
    result = await check_thresholds_node(state)
    assert result["alerts"][0]["severity"] == "high"
