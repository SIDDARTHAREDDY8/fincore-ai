"""
Unit tests for LangGraph agents.

All LLM calls are mocked — tests verify graph structure,
state transitions, threshold logic, and trace recording.
No Anthropic API key or network required.
"""
import pytest
from unittest.mock import AsyncMock, patch


# ─── Budget monitor agent ───────────────────────────────────────────────────

class TestBudgetMonitorNoAlerts:
    async def test_low_spending_produces_no_alerts(self):
        from app.agents.budget_monitor import budget_monitor_graph

        state = {
            "user_id": "test-user",
            "spending_data": [
                {"category": "food_dining",   "total": 200.0, "count": 10},
                {"category": "entertainment", "total":  50.0, "count":  3},
            ],
            "alerts": [],
            "report": "",
        }

        # No LLM call when there are no alerts — report is hardcoded
        result = await budget_monitor_graph.ainvoke(state)

        assert result["alerts"] == []
        # Implementation short-circuits with a fixed message when all categories are OK
        assert "within budget" in result["report"].lower()


class TestBudgetMonitorWithAlerts:
    async def test_overspending_generates_alert(self):
        from app.agents.budget_monitor import budget_monitor_graph

        state = {
            "user_id": "test-user",
            "spending_data": [
                {"category": "food_dining", "total": 900.0, "count": 30},
            ],
            "alerts": [],
            "report": "",
        }

        with patch("app.agents.budget_monitor.llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(
                return_value=type("R", (), {"content": "You exceeded food budget."})()
            )
            result = await budget_monitor_graph.ainvoke(state)

        assert len(result["alerts"]) == 1
        alert = result["alerts"][0]
        assert alert["category"] == "food_dining"
        assert alert["pct_over"] == pytest.approx(50.0)
        assert alert["severity"] == "medium"

    async def test_severe_overspending_is_high_severity(self):
        from app.agents.budget_monitor import check_thresholds_node

        state = {
            "user_id": "test-user",
            "spending_data": [{"category": "food_dining", "total": 1200.0, "count": 40}],
            "alerts": [],
            "report": "",
        }
        result = await check_thresholds_node(state)
        assert result["alerts"][0]["severity"] == "high"

    async def test_multiple_categories_each_get_alerts(self):
        from app.agents.budget_monitor import check_thresholds_node

        state = {
            "user_id": "test-user",
            "spending_data": [
                {"category": "food_dining",   "total": 900.0, "count": 30},
                {"category": "shopping",      "total": 800.0, "count": 20},
                {"category": "entertainment", "total": 100.0, "count":  5},
            ],
            "alerts": [],
            "report": "",
        }
        result = await check_thresholds_node(state)
        # food_dining and shopping should both alert; entertainment is under threshold
        alerted_categories = {a["category"] for a in result["alerts"]}
        assert "food_dining" in alerted_categories
        assert "shopping" in alerted_categories
        assert "entertainment" not in alerted_categories


# ─── Financial advisor agent ────────────────────────────────────────────────

class TestFinancialAdvisorGraph:
    async def test_graph_runs_all_three_nodes(self):
        """
        build_advisor_graph → ainvoke should run retrieve_context,
        analyze_spending, and generate_advice, returning a populated
        execution_trace with all three nodes.
        """
        from app.agents.financial_advisor import build_advisor_graph

        mock_db = AsyncMock()
        fake_llm_response = type("R", (), {"content": "Good financial advice here."})()

        fake_context = [
            {"content": "2026-05-01: Starbucks $8.50 [food_dining]", "similarity": 0.42, "method": "vector"},
            {"content": "2026-05-02: Amazon $99.00 [shopping]",       "similarity": 0.38, "method": "vector"},
        ]

        with patch("app.agents.financial_advisor.similarity_search",
                   AsyncMock(return_value=fake_context)):
            with patch("app.agents.financial_advisor.llm") as mock_llm:
                mock_llm.ainvoke = AsyncMock(return_value=fake_llm_response)

                graph = build_advisor_graph(mock_db)
                final_state = await graph.ainvoke({
                    "user_id": "test-user-id",
                    "query": "Where am I overspending?",
                    "messages": [],
                    "retrieved_context": [],
                    "analysis": "",
                    "retrieval_method": "none",
                    "execution_trace": [],
                })

        # All three nodes must be in the trace
        trace_nodes = [s["node"] for s in final_state["execution_trace"]]
        assert "retrieve_context"  in trace_nodes
        assert "analyze_spending"  in trace_nodes
        assert "generate_advice"   in trace_nodes

    async def test_execution_trace_records_timing(self):
        """Each trace step must have a positive ms value."""
        from app.agents.financial_advisor import build_advisor_graph

        mock_db = AsyncMock()
        fake_response = type("R", (), {"content": "Save money on dining."})()
        fake_context = [
            {"content": "2026-05-01: McDonald's $12.00 [food_dining]", "similarity": 0.5, "method": "vector"},
        ]

        with patch("app.agents.financial_advisor.similarity_search",
                   AsyncMock(return_value=fake_context)):
            with patch("app.agents.financial_advisor.llm") as mock_llm:
                mock_llm.ainvoke = AsyncMock(return_value=fake_response)
                graph = build_advisor_graph(mock_db)
                final_state = await graph.ainvoke({
                    "user_id": "u1",
                    "query": "food budget",
                    "messages": [],
                    "retrieved_context": [],
                    "analysis": "",
                    "retrieval_method": "none",
                    "execution_trace": [],
                })

        for step in final_state["execution_trace"]:
            assert step["ms"] >= 0, f"Node {step['node']} has negative timing"

    async def test_retrieval_method_propagates_to_state(self):
        """retrieval_method in state must reflect what similarity_search actually used."""
        from app.agents.financial_advisor import build_advisor_graph

        mock_db = AsyncMock()
        fake_response = type("R", (), {"content": "Here is advice."})()
        fulltext_context = [
            {"content": "2026-04-01: Shell Gas $45.00 [transportation]", "similarity": 0.07, "method": "fulltext"},
        ]

        with patch("app.agents.financial_advisor.similarity_search",
                   AsyncMock(return_value=fulltext_context)):
            with patch("app.agents.financial_advisor.llm") as mock_llm:
                mock_llm.ainvoke = AsyncMock(return_value=fake_response)
                graph = build_advisor_graph(mock_db)
                final_state = await graph.ainvoke({
                    "user_id": "u2",
                    "query": "gas expenses",
                    "messages": [],
                    "retrieved_context": [],
                    "analysis": "",
                    "retrieval_method": "none",
                    "execution_trace": [],
                })

        assert final_state["retrieval_method"] == "fulltext"
        retrieve_step = next(s for s in final_state["execution_trace"] if s["node"] == "retrieve_context")
        assert retrieve_step["method"] == "fulltext"

    async def test_no_context_returns_gracefully(self):
        """Graph should not crash when RAG returns no results."""
        from app.agents.financial_advisor import build_advisor_graph

        mock_db = AsyncMock()
        fake_response = type("R", (), {"content": "No data available."})()

        with patch("app.agents.financial_advisor.similarity_search",
                   AsyncMock(return_value=[])):
            with patch("app.agents.financial_advisor.llm") as mock_llm:
                mock_llm.ainvoke = AsyncMock(return_value=fake_response)
                graph = build_advisor_graph(mock_db)
                final_state = await graph.ainvoke({
                    "user_id": "u3",
                    "query": "any question",
                    "messages": [],
                    "retrieved_context": [],
                    "analysis": "",
                    "retrieval_method": "none",
                    "execution_trace": [],
                })

        assert final_state["retrieval_method"] == "none"
        assert len(final_state["execution_trace"]) == 3
