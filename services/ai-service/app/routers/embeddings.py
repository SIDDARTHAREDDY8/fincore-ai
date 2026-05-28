"""
Embeddings backfill router.

The demo seeder writes transactions directly to PostgreSQL — it never
publishes to Kafka, so the Kafka consumer never embeds them.

This endpoint reads all transactions for a user from the DB, builds the
same text content the Kafka consumer would have built, and calls
upsert_transaction_embedding for each one.  After this runs, the pgvector
similarity search path works and OpenAI credits are actually consumed.
"""
import logging
from fastapi import APIRouter, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import text
from app.rag.embeddings import upsert_transaction_embedding
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

async_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
engine = create_async_engine(async_url)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

router = APIRouter(prefix="/embeddings", tags=["Embeddings"])


def _txn_to_text(row) -> str:
    """
    Matches the text format used by the Kafka consumer in kafka_consumer.py
    so embeddings are consistent whether created live or via backfill.
    """
    date = str(row[4]) if row[4] else "unknown"
    merchant = row[2] or row[1] or "unknown"
    amount = abs(float(row[3])) if row[3] else 0.0
    category = str(row[5]).replace("_", " ") if row[5] else "other"
    channel = row[6] or "unknown"
    return f"{date}: {merchant} ${amount:.2f} [{category}] via {channel}"


@router.post("/backfill")
async def backfill_embeddings(user_id: str):
    """
    Embed all transactions for a user that do not yet have a pgvector entry.
    Idempotent — safe to call multiple times (uses ON CONFLICT DO UPDATE).
    """
    async with AsyncSessionLocal() as db:
        try:
            # Load transactions that have no embedding yet
            result = await db.execute(
                text("""
                    SELECT
                        t.id,
                        t.description,
                        t.merchant_name,
                        t.amount,
                        t.transaction_date,
                        CAST(t.category AS TEXT),
                        t.payment_channel
                    FROM transactions t
                    JOIN accounts a ON t.account_id = a.id
                    WHERE a.user_id = :user_id
                      AND t.id NOT IN (
                          SELECT transaction_id FROM transaction_embeddings
                          WHERE user_id = :user_id
                      )
                    ORDER BY t.transaction_date DESC
                """),
                {"user_id": user_id},
            )
            rows = result.fetchall()

            if not rows:
                return {
                    "embedded": 0,
                    "message": "All transactions already embedded.",
                    "model": settings.embedding_model,
                }

            logger.info(
                "[backfill] user=%s embedding %d transactions via OpenAI %s",
                user_id, len(rows), settings.embedding_model,
            )

            embedded = 0
            errors = 0
            for row in rows:
                txn_id = str(row[0])
                text_content = _txn_to_text(row)
                try:
                    await upsert_transaction_embedding(db, txn_id, user_id, text_content)
                    embedded += 1
                    if embedded % 10 == 0:
                        logger.info("[backfill] progress %d/%d", embedded, len(rows))
                except Exception as e:
                    logger.error("[backfill] failed txn=%s: %s", txn_id, e)
                    errors += 1

            logger.info(
                "[backfill] complete — embedded=%d errors=%d",
                embedded, errors,
            )

            return {
                "embedded": embedded,
                "errors": errors,
                "total": len(rows),
                "model": settings.embedding_model,
                "message": f"Embedded {embedded}/{len(rows)} transactions using {settings.embedding_model}.",
            }

        except Exception as e:
            logger.error("[backfill] fatal: %s", e, exc_info=True)
            raise HTTPException(status_code=500, detail=f"Backfill failed: {str(e)}")


@router.get("/status")
async def embedding_status(user_id: str):
    """How many transactions have pgvector embeddings vs total."""
    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                text("""
                    SELECT
                        COUNT(DISTINCT t.id) AS total_transactions,
                        COUNT(DISTINCT te.transaction_id) AS embedded_transactions
                    FROM transactions t
                    JOIN accounts a ON t.account_id = a.id
                    LEFT JOIN transaction_embeddings te ON te.transaction_id = t.id
                    WHERE a.user_id = :user_id
                """),
                {"user_id": user_id},
            )
            row = result.fetchone()
            total = row[0] if row else 0
            embedded = row[1] if row else 0
            return {
                "total_transactions": total,
                "embedded": embedded,
                "missing": total - embedded,
                "pct": round(embedded / total * 100, 1) if total else 0,
                "rag_mode": "vector" if embedded > 0 else "fulltext_fallback",
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
