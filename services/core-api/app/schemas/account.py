from pydantic import BaseModel, field_validator
from typing import Optional
from decimal import Decimal
from datetime import datetime
from app.models.account import AccountType


class AccountResponse(BaseModel):
    id: str
    institution_name: str
    account_name: str
    account_type: AccountType
    mask: Optional[str]
    current_balance: Decimal
    available_balance: Decimal
    currency: str
    created_at: datetime

    @field_validator("id", mode="before")
    @classmethod
    def coerce_uuid(cls, v):
        return str(v)

    class Config:
        from_attributes = True


class PlaidLinkTokenResponse(BaseModel):
    link_token: str
    expiration: str


class PlaidExchangeRequest(BaseModel):
    public_token: str
    institution_name: str
