"""
Budget management endpoints.

GET  /budgets   — returns the current user's monthly limits.
                  Falls back to system defaults for categories the user
                  hasn't configured yet.
PUT  /budgets   — upserts all budget limits for the current user.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field
from typing import List
from app.database import get_db
from app.models.budget import Budget, DEFAULT_BUDGETS
from app.models.user import User
from app.middleware.auth import get_current_user

router = APIRouter(prefix="/budgets", tags=["Budgets"])


class BudgetItem(BaseModel):
    category: str
    monthly_limit: float = Field(..., gt=0)


class BudgetsResponse(BaseModel):
    budgets: List[BudgetItem]


@router.get("", response_model=BudgetsResponse)
async def get_budgets(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the user's saved budgets, filling gaps with system defaults."""
    result = await db.execute(
        select(Budget).where(Budget.user_id == current_user.id)
    )
    saved = {row.category: float(row.monthly_limit) for row in result.scalars().all()}

    budgets = [
        BudgetItem(category=cat, monthly_limit=saved.get(cat, default))
        for cat, default in DEFAULT_BUDGETS.items()
    ]
    return BudgetsResponse(budgets=budgets)


@router.put("", response_model=BudgetsResponse)
async def update_budgets(
    payload: BudgetsResponse,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upsert monthly limits. Only categories in DEFAULT_BUDGETS are accepted."""
    for item in payload.budgets:
        if item.category not in DEFAULT_BUDGETS:
            continue  # silently ignore unknown categories

        result = await db.execute(
            select(Budget).where(
                Budget.user_id == current_user.id,
                Budget.category == item.category,
            )
        )
        row = result.scalar_one_or_none()
        if row:
            row.monthly_limit = item.monthly_limit
        else:
            db.add(Budget(
                user_id=current_user.id,
                category=item.category,
                monthly_limit=item.monthly_limit,
            ))

    await db.commit()
    return await get_budgets(current_user, db)
