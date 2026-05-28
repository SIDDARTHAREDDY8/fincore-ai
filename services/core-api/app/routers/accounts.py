from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from app.database import get_db
from app.models.user import User
from app.models.account import Account
from app.schemas.account import AccountResponse, PlaidLinkTokenResponse, PlaidExchangeRequest
from app.middleware.auth import get_current_user
from app.services.plaid_service import create_link_token, exchange_public_token

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get("", response_model=List[AccountResponse])
async def list_accounts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Account).where(Account.user_id == current_user.id))
    return result.scalars().all()


@router.post("/plaid/link-token", response_model=PlaidLinkTokenResponse)
async def get_link_token(current_user: User = Depends(get_current_user)):
    token_data = await create_link_token(str(current_user.id))
    return token_data


@router.post("/plaid/exchange", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
async def exchange_token(
    payload: PlaidExchangeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    account = await exchange_public_token(db, current_user, payload.public_token, payload.institution_name)
    return account


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    account_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Account).where(Account.id == account_id, Account.user_id == current_user.id)
    )
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    await db.delete(account)
    await db.commit()
