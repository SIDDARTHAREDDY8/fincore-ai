from sqlalchemy import Column, String, Numeric, DateTime, func, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.database import Base

# Hardcoded defaults used only when a user has never saved their own limits.
# Once they save, the DB values take over entirely.
DEFAULT_BUDGETS: dict[str, float] = {
    "food_dining":    600.0,
    "shopping":       400.0,
    "entertainment":  200.0,
    "transportation": 300.0,
    "utilities":      300.0,
}


class Budget(Base):
    __tablename__ = "budgets"
    __table_args__ = (UniqueConstraint("user_id", "category", name="uq_budget_user_category"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    category = Column(String(100), nullable=False)
    monthly_limit = Column(Numeric(12, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
