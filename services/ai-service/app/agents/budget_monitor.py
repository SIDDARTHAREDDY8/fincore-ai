"""
Budget monitor agent — proactively analyzes spending and surfaces alerts.

Graph:
  fetch_spending → check_thresholds → classify_alerts → generate_report
"""
from typing import TypedDict, List
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END
from app.config import get_settings

settings = get_settings()

llm = ChatAnthropic(
    model=settings.claude_model,
    api_key=settings.anthropic_api_key,
    max_tokens=2048,
)

BUDGET_THRESHOLDS = {
    "food_dining": 600,
    "shopping": 400,
    "entertainment": 200,
    "transportation": 300,
    "utilities": 300,
}


class BudgetState(TypedDict):
    user_id: str
    spending_data: List[dict]
    alerts: List[dict]
    report: str


async def check_thresholds_node(state: BudgetState) -> BudgetState:
    alerts = []
    for item in state["spending_data"]:
        category = item.get("category")
        total = float(item.get("total", 0))
        threshold = BUDGET_THRESHOLDS.get(category)

        if threshold and total > threshold:
            pct_over = round((total - threshold) / threshold * 100, 1)
            alerts.append({
                "category": category,
                "spent": total,
                "budget": threshold,
                "over_by": total - threshold,
                "pct_over": pct_over,
                "severity": "high" if pct_over > 50 else "medium",
            })

    return {**state, "alerts": alerts}


async def generate_report_node(state: BudgetState) -> BudgetState:
    if not state["alerts"]:
        return {**state, "report": "All spending categories are within budget. Great job!"}

    alerts_text = "\n".join([
        f"- {a['category'].replace('_', ' ').title()}: spent ${a['spent']:.2f} "
        f"(budget ${a['budget']:.2f}, {a['pct_over']}% over) — {a['severity']} priority"
        for a in state["alerts"]
    ])

    response = await llm.ainvoke([
        SystemMessage(content="You are a friendly financial coach. Provide brief, actionable budget alerts."),
        HumanMessage(content=f"""
The user has exceeded budget in these categories this month:
{alerts_text}

Write a friendly but firm budget report (3-5 sentences) with specific actions they can take.
"""),
    ])
    return {**state, "report": response.content}


def build_budget_monitor_graph():
    workflow = StateGraph(BudgetState)
    workflow.add_node("check_thresholds", check_thresholds_node)
    workflow.add_node("generate_report", generate_report_node)
    workflow.set_entry_point("check_thresholds")
    workflow.add_edge("check_thresholds", "generate_report")
    workflow.add_edge("generate_report", END)
    return workflow.compile()


budget_monitor_graph = build_budget_monitor_graph()
