from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional
from app.agents.budget_monitor import build_budget_monitor_graph

router = APIRouter(prefix="/insights", tags=["AI Insights"])


class SpendingItem(BaseModel):
    category: str
    total: float
    count: int


class BudgetLimit(BaseModel):
    category: str
    monthly_limit: float = Field(..., gt=0)


class BudgetReportRequest(BaseModel):
    user_id: str
    spending_data: List[SpendingItem]
    # Caller passes the user's actual saved budgets.
    # If omitted the agent falls back to its hardcoded defaults.
    budgets: Optional[List[BudgetLimit]] = None


class BudgetAlert(BaseModel):
    category: str
    spent: float
    budget: float
    over_by: float
    pct_over: float
    severity: str


class BudgetReportResponse(BaseModel):
    alerts: List[BudgetAlert]
    report: str
    has_alerts: bool


@router.post("/budget-report", response_model=BudgetReportResponse)
async def get_budget_report(payload: BudgetReportRequest):
    try:
        # Build a thresholds dict from the caller-supplied budgets (or empty →
        # budget_monitor falls back to its own DEFAULT_BUDGETS).
        thresholds = (
            {b.category: b.monthly_limit for b in payload.budgets}
            if payload.budgets
            else {}
        )

        graph = build_budget_monitor_graph(thresholds)
        initial_state = {
            "user_id": payload.user_id,
            "spending_data": [item.model_dump() for item in payload.spending_data],
            "alerts": [],
            "report": "",
        }
        final_state = await graph.ainvoke(initial_state)

        return BudgetReportResponse(
            alerts=final_state["alerts"],
            report=final_state["report"],
            has_alerts=len(final_state["alerts"]) > 0,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")
