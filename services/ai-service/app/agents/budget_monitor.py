"""
Budget monitor agent — proactively analyzes spending and surfaces alerts.

Graph:  check_thresholds → generate_report → END

Thresholds come from the caller (the user's saved budgets in Postgres).
The DEFAULT_BUDGETS are only used as a fallback when no budgets are passed.
"""
from typing import TypedDict, List, Dict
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

# Used ONLY when the caller passes no budgets (e.g. in tests or legacy callers).
DEFAULT_BUDGETS: Dict[str, float] = {
    "food_dining":    600.0,
    "shopping":       400.0,
    "entertainment":  200.0,
    "transportation": 300.0,
    "utilities":      300.0,
}


class BudgetState(TypedDict):
    user_id: str
    spending_data: List[dict]
    thresholds: Dict[str, float]   # user's actual budgets, injected at invocation time
    alerts: List[dict]
    report: str


async def check_thresholds_node(state: BudgetState) -> BudgetState:
    thresholds = state.get("thresholds") or DEFAULT_BUDGETS
    alerts = []
    for item in state["spending_data"]:
        category = item.get("category")
        total = float(item.get("total", 0))
        threshold = thresholds.get(category)

        if threshold and total > threshold:
            pct_over = round((total - threshold) / threshold * 100, 1)
            alerts.append({
                "category": category,
                "spent": total,
                "budget": float(threshold),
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
The user has exceeded their monthly budget in these categories:
{alerts_text}

Write a friendly but firm budget report (3-5 sentences) with specific actions they can take.
"""),
    ])
    return {**state, "report": response.content}


def build_budget_monitor_graph(thresholds: Dict[str, float] | None = None):
    """
    Compile a new graph instance.

    thresholds  — the user's saved monthly limits.  Pass {} or None to fall
                  back to DEFAULT_BUDGETS inside check_thresholds_node.
    """
    # Embed the caller-supplied thresholds into the initial state by wrapping
    # the node in a closure so the compiled graph carries them.
    resolved = thresholds if thresholds else {}

    async def _check(state: BudgetState) -> BudgetState:
        return await check_thresholds_node({**state, "thresholds": resolved})

    workflow = StateGraph(BudgetState)
    workflow.add_node("check_thresholds", _check)
    workflow.add_node("generate_report", generate_report_node)
    workflow.set_entry_point("check_thresholds")
    workflow.add_edge("check_thresholds", "generate_report")
    workflow.add_edge("generate_report", END)
    return workflow.compile()


# Module-level instance used by tests that don't supply thresholds.
budget_monitor_graph = build_budget_monitor_graph()
