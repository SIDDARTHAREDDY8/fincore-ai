from pydantic import BaseModel, field_validator
from typing import Optional, List
from decimal import Decimal
from datetime import date, datetime
from app.models.transaction import TransactionCategory


class TransactionResponse(BaseModel):
    id: str
    account_id: str
    amount: Decimal
    currency: str
    description: str
    merchant_name: Optional[str]
    category: TransactionCategory
    transaction_date: date
    is_pending: bool
    payment_channel: Optional[str]

    @field_validator("id", "account_id", mode="before")
    @classmethod
    def coerce_uuid(cls, v):
        return str(v)

    class Config:
        from_attributes = True


class TransactionListResponse(BaseModel):
    transactions: List[TransactionResponse]
    total: int
    page: int
    size: int


class SpendingByCategory(BaseModel):
    category: str
    total: Decimal
    count: int
    percentage: float


class MonthlyAnalytics(BaseModel):
    month: str
    total_spent: Decimal
    total_income: Decimal
    net: Decimal
    by_category: List[SpendingByCategory]
