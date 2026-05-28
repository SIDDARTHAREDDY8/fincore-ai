import asyncio
import logging
import logging.config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
from app.routers import chat, insights, embeddings
from app.services.kafka_consumer import consume_transactions
from app.config import get_settings

# Show INFO logs from our own modules so LangGraph/RAG step traces are visible
logging.config.dictConfig({
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {"format": "%(levelname)s:     %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "default"},
    },
    "loggers": {
        "app": {"level": "INFO", "handlers": ["console"], "propagate": False},
    },
    "root": {"level": "WARNING"},
})

logger = logging.getLogger(__name__)
settings = get_settings()

async_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
engine = create_async_engine(async_url)


async def ensure_embeddings_table():
    async with engine.begin() as conn:
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS transaction_embeddings (
                transaction_id UUID PRIMARY KEY,
                user_id UUID NOT NULL,
                content TEXT NOT NULL,
                embedding vector(1536),
                created_at TIMESTAMPTZ DEFAULT now()
            )
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_txn_embeddings_user
            ON transaction_embeddings (user_id)
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_txn_embeddings_vector
            ON transaction_embeddings USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100)
        """))


@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_embeddings_table()
    kafka_task = asyncio.create_task(consume_transactions())
    logger.info("AI Service started — Kafka consumer running")
    yield
    kafka_task.cancel()
    await engine.dispose()


app = FastAPI(
    title="FinCore AI — AI Service",
    version="1.0.0",
    description="LangGraph agents + RAG pipeline for financial intelligence",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(insights.router)
app.include_router(embeddings.router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "ai-service", "environment": settings.environment}
