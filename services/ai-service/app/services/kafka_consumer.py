"""
Kafka consumer — listens to txn.processed topic and indexes embeddings.
Runs as a background task on service startup.
"""
import json
import asyncio
from aiokafka import AIOKafkaConsumer
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from app.rag.embeddings import upsert_transaction_embedding
from app.config import get_settings
import logging

logger = logging.getLogger(__name__)
settings = get_settings()

async_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
engine = create_async_engine(async_url)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def transaction_to_text(txn: dict) -> str:
    return (
        f"{txn.get('transaction_date', 'unknown date')}: "
        f"{txn.get('merchant_name') or txn.get('description', 'unknown')} "
        f"${abs(float(txn.get('amount', 0))):.2f} "
        f"[{txn.get('category', 'other')}] "
        f"via {txn.get('payment_channel', 'unknown')}"
    )


async def consume_transactions():
    consumer = AIOKafkaConsumer(
        "txn.processed",
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id="ai-service-embedder",
        auto_offset_reset="earliest",
        value_deserializer=lambda m: json.loads(m.decode("utf-8")),
    )

    await consumer.start()
    logger.info("Kafka consumer started — listening on txn.processed")

    try:
        async for msg in consumer:
            txn = msg.value
            text_content = transaction_to_text(txn)

            async with AsyncSessionLocal() as db:
                try:
                    await upsert_transaction_embedding(
                        db,
                        transaction_id=txn["id"],
                        user_id=txn["user_id"],
                        text_content=text_content,
                    )
                    logger.info(f"Embedded transaction {txn['id']}")
                except Exception as e:
                    logger.error(f"Failed to embed transaction {txn.get('id')}: {e}")
    finally:
        await consumer.stop()
