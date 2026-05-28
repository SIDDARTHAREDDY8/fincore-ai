from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List
from app.agents.budget_monitor import budget_monitor_graph

router = APIRouter(prefix="/insights", tags=["AI Insights"])


class SpendingItem(BaseModel):
    category: str
    total: float
    count: int


class BudgetReportRequest(BaseModel):
    user_id: str
    spending_data: List[SpendingItem]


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
        initial_state = {
            "user_id": payload.user_id,
            "spending_data": [item.model_dump() for item in payload.spending_data],
            "alerts": [],
            "report": "",
        }
        final_state = await budget_monitor_graph.ainvoke(initial_state)

        return BudgetReportResponse(
            alerts=final_state["alerts"],
            report=final_state["report"],
            has_alerts=len(final_state["alerts"]) > 0,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")
