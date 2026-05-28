from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from app.database import get_db
from app.models.user import User
from app.middleware.auth import get_current_user
from app.services.demo_seeder import seed_demo_data

router = APIRouter(prefix="/demo", tags=["Demo Mode"])


class DemoSeedResponse(BaseModel):
    message: str
    accounts_created: int
    transactions_created: int
    date_range: str
    already_seeded: bool


@router.post("/seed", response_model=DemoSeedResponse)
async def seed_demo(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Seeds the authenticated user's account with 90 days of realistic
    fake transactions across all categories. Safe to call multiple times
    (idempotent — won't duplicate if already seeded).
    """
    result = await seed_demo_data(db, current_user)

    if result["already_seeded"]:
        return DemoSeedResponse(
            message="Demo data already loaded. Your dashboard is ready.",
            accounts_created=0,
            transactions_created=0,
            date_range="",
            already_seeded=True,
        )

    return DemoSeedResponse(
        message=f"Demo data loaded! {result['transactions_created']} transactions across 90 days.",
        accounts_created=result["accounts_created"],
        transactions_created=result["transactions_created"],
        date_range=result["date_range"],
        already_seeded=False,
    )
