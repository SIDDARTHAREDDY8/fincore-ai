from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from typing import Optional
from datetime import date
from app.database import get_db
from app.models.user import User
from app.models.account import Account
from app.models.transaction import Transaction, TransactionCategory
from app.schemas.transaction import TransactionListResponse, TransactionResponse, MonthlyAnalytics, SpendingByCategory
from app.middleware.auth import get_current_user
from decimal import Decimal

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("", response_model=TransactionListResponse)
async def list_transactions(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    account_id: Optional[str] = None,
    category: Optional[TransactionCategory] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_accounts = await db.execute(
        select(Account.id).where(Account.user_id == current_user.id)
    )
    account_ids = [row[0] for row in user_accounts.fetchall()]

    filters = [Transaction.account_id.in_(account_ids)]
    if account_id:
        filters.append(Transaction.account_id == account_id)
    if category:
        filters.append(Transaction.category == category)
    if start_date:
        filters.append(Transaction.transaction_date >= start_date)
    if end_date:
        filters.append(Transaction.transaction_date <= end_date)

    count_result = await db.execute(
        select(func.count()).select_from(Transaction).where(and_(*filters))
    )
    total = count_result.scalar()

    result = await db.execute(
        select(Transaction)
        .where(and_(*filters))
        .order_by(Transaction.transaction_date.desc())
        .offset((page - 1) * size)
        .limit(size)
    )
    transactions = result.scalars().all()

    return TransactionListResponse(
        transactions=transactions,
        total=total,
        page=page,
        size=size,
    )


@router.get("/analytics/monthly", response_model=MonthlyAnalytics)
async def monthly_analytics(
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_accounts = await db.execute(
        select(Account.id).where(Account.user_id == current_user.id)
    )
    account_ids = [row[0] for row in user_accounts.fetchall()]

    result = await db.execute(
        select(
            Transaction.category,
            func.sum(Transaction.amount).label("total"),
            func.count(Transaction.id).label("count"),
        )
        .where(
            and_(
                Transaction.account_id.in_(account_ids),
                func.extract("year", Transaction.transaction_date) == year,
                func.extract("month", Transaction.transaction_date) == month,
                Transaction.is_pending == False,
            )
        )
        .group_by(Transaction.category)
    )
    rows = result.fetchall()

    total_spent = sum(abs(r.total) for r in rows if r.total < 0)
    total_income = sum(r.total for r in rows if r.total > 0)

    by_category = [
        SpendingByCategory(
            category=r.category.value,
            total=abs(r.total),
            count=r.count,
            percentage=round(float(abs(r.total)) / float(total_spent) * 100, 2) if total_spent else 0,
        )
        for r in rows if r.total < 0
    ]

    return MonthlyAnalytics(
        month=f"{year}-{month:02d}",
        total_spent=total_spent,
        total_income=total_income,
        net=total_income - total_spent,
        by_category=by_category,
    )
