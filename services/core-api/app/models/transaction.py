from sqlalchemy import Column, String, Numeric, Date, DateTime, ForeignKey, func, Enum, Text, Boolean
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
import uuid
import enum
from app.database import Base


class TransactionCategory(str, enum.Enum):
    food_dining = "food_dining"
    shopping = "shopping"
    transportation = "transportation"
    entertainment = "entertainment"
    utilities = "utilities"
    healthcare = "healthcare"
    travel = "travel"
    income = "income"
    transfer = "transfer"
    other = "other"


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id = Column(UUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False)
    plaid_transaction_id = Column(String(255), unique=True, nullable=True)
    amount = Column(Numeric(15, 2), nullable=False)
    currency = Column(String(3), default="USD")
    description = Column(String(500), nullable=False)
    merchant_name = Column(String(255), nullable=True)
    category = Column(Enum(TransactionCategory), default=TransactionCategory.other)
    plaid_category = Column(JSONB, nullable=True)
    transaction_date = Column(Date, nullable=False)
    is_pending = Column(Boolean, default=False)
    location = Column(JSONB, nullable=True)
    payment_channel = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    account = relationship("Account", back_populates="transactions")
