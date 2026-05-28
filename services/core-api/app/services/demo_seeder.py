"""
Demo Mode Seeder
Seeds a user's account with 90 days of realistic fake transactions.
This lets recruiters/reviewers see the full platform without Plaid.
"""
import random
from datetime import date, timedelta
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.account import Account, AccountType
from app.models.transaction import Transaction, TransactionCategory
from app.models.user import User

# ─── Realistic merchant data per category ─────────────────────────
MERCHANTS = {
    TransactionCategory.food_dining: [
        ("Chipotle Mexican Grill", 12.50, 18.75),
        ("Starbucks", 5.25, 8.50),
        ("McDonald's", 8.00, 14.50),
        ("Domino's Pizza", 18.00, 32.00),
        ("Whole Foods Market", 45.00, 120.00),
        ("Panera Bread", 11.00, 17.00),
        ("Chick-fil-A", 9.50, 15.00),
        ("Sweetgreen", 13.00, 18.00),
    ],
    TransactionCategory.shopping: [
        ("Amazon", 25.00, 150.00),
        ("Target", 35.00, 120.00),
        ("Walmart", 40.00, 200.00),
        ("Apple Store", 29.00, 399.00),
        ("Nike", 55.00, 120.00),
        ("IKEA", 80.00, 350.00),
        ("Best Buy", 49.00, 299.00),
        ("H&M", 25.00, 80.00),
    ],
    TransactionCategory.transportation: [
        ("Uber", 8.50, 32.00),
        ("Lyft", 9.00, 28.00),
        ("Shell Gas Station", 45.00, 75.00),
        ("BP Gas Station", 40.00, 70.00),
        ("MTA Metro Card", 33.00, 33.00),
        ("EZPass Toll", 5.00, 15.00),
    ],
    TransactionCategory.entertainment: [
        ("Netflix", 15.99, 15.99),
        ("Spotify", 9.99, 9.99),
        ("Steam", 9.99, 59.99),
        ("AMC Theaters", 14.00, 28.00),
        ("PlayStation Store", 9.99, 69.99),
        ("YouTube Premium", 13.99, 13.99),
    ],
    TransactionCategory.utilities: [
        ("AT&T", 85.00, 120.00),
        ("Con Edison Electric", 75.00, 180.00),
        ("Verizon", 90.00, 130.00),
        ("National Grid Gas", 45.00, 120.00),
        ("Internet Service", 60.00, 80.00),
    ],
    TransactionCategory.healthcare: [
        ("CVS Pharmacy", 15.00, 65.00),
        ("Walgreens", 12.00, 55.00),
        ("Doctor Copay", 20.00, 40.00),
        ("Dental Office", 75.00, 200.00),
        ("Gym Membership", 25.00, 55.00),
    ],
    TransactionCategory.income: [
        ("Direct Deposit - Employer", 2500.00, 3500.00),
        ("Freelance Payment", 500.00, 1500.00),
    ],
    TransactionCategory.transfer: [
        ("Venmo Transfer", 20.00, 150.00),
        ("Zelle Transfer", 50.00, 300.00),
    ],
}

PAYMENT_CHANNELS = ["online", "in store", "in store", "in store", "online"]


def make_transaction(account_id, txn_date: date, category: TransactionCategory) -> Transaction:
    merchants = MERCHANTS[category]
    name, min_amt, max_amt = random.choice(merchants)
    amount = round(random.uniform(min_amt, max_amt), 2)

    # Income is positive (money coming in), everything else negative (money going out)
    if category == TransactionCategory.income:
        amount = abs(amount)
    else:
        amount = -abs(amount)

    return Transaction(
        account_id=account_id,
        plaid_transaction_id=f"demo_{random.randint(100000, 999999)}",
        amount=Decimal(str(amount)),
        currency="USD",
        description=name,
        merchant_name=name,
        category=category,
        transaction_date=txn_date,
        is_pending=False,
        payment_channel=random.choice(PAYMENT_CHANNELS),
    )


async def seed_demo_data(db: AsyncSession, user: User) -> dict:
    """
    Creates a demo checking account + 90 days of realistic transactions.
    Returns summary of what was seeded.
    """
    # Check if demo account already exists
    existing = await db.execute(
        select(Account).where(
            Account.user_id == user.id,
            Account.institution_name == "FinCore Demo Bank"
        )
    )
    if existing.scalar_one_or_none():
        return {"already_seeded": True}

    # Create demo checking account
    account = Account(
        user_id=user.id,
        institution_name="FinCore Demo Bank",
        account_name="Demo Checking ••4242",
        account_type=AccountType.checking,
        mask="4242",
        current_balance=Decimal("8432.50"),
        available_balance=Decimal("8232.50"),
        currency="USD",
    )
    db.add(account)
    await db.flush()  # Get the account ID

    # Create demo savings account
    savings = Account(
        user_id=user.id,
        institution_name="FinCore Demo Bank",
        account_name="Demo Savings ••8891",
        account_type=AccountType.savings,
        mask="8891",
        current_balance=Decimal("14250.00"),
        available_balance=Decimal("14250.00"),
        currency="USD",
    )
    db.add(savings)

    # Generate 90 days of transactions
    transactions = []
    today = date.today()

    # Transaction frequency map: category → (times per month, variance)
    frequency = {
        TransactionCategory.food_dining: (18, 5),
        TransactionCategory.shopping: (6, 3),
        TransactionCategory.transportation: (10, 4),
        TransactionCategory.entertainment: (3, 1),
        TransactionCategory.utilities: (3, 0),
        TransactionCategory.healthcare: (2, 1),
        TransactionCategory.income: (2, 0),  # 2 paychecks per month
        TransactionCategory.transfer: (2, 1),
    }

    for days_ago in range(90):
        txn_date = today - timedelta(days=days_ago)

        for category, (per_month, variance) in frequency.items():
            # Convert monthly frequency to daily probability
            daily_prob = (per_month + random.randint(-variance, variance)) / 30.0
            if random.random() < daily_prob:
                transactions.append(make_transaction(account.id, txn_date, category))

    db.add_all(transactions)
    await db.commit()

    return {
        "already_seeded": False,
        "accounts_created": 2,
        "transactions_created": len(transactions),
        "date_range": f"{today - timedelta(days=90)} to {today}",
    }
