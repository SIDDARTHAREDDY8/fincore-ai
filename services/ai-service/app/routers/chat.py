import logging
from fastapi import APIRouter, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import text
from pydantic import BaseModel
from typing import List, Optional
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

async_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
engine = create_async_engine(async_url)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

router = APIRouter(prefix="/chat", tags=["AI Chat"])


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    user_id: str
    query: str
    history: Optional[List[ChatMessage]] = []


class ChatResponse(BaseModel):
    answer: str
    context_used: int
    analysis: str


async def fetch_recent_transactions(db: AsyncSession, user_id: str, limit: int = 30) -> List[dict]:
    """
    Direct DB fallback: fetch recent transactions when RAG embeddings are unavailable.
    Returns a list of dicts ready to be formatted as context.
    """
    result = await db.execute(
        text("""
            SELECT
                t.description,
                t.merchant_name,
                t.amount,
                t.currency,
                t.category,
                t.transaction_date
            FROM transactions t
            JOIN accounts a ON t.account_id = a.id
            WHERE a.user_id = :user_id
              AND t.amount < 0
            ORDER BY t.transaction_date DESC
            LIMIT :limit
        """),
        {"user_id": user_id, "limit": limit},
    )
    rows = result.fetchall()
    return [
        {
            "content": (
                f"{row[5]} | {row[4]} | {row[0]} ({row[1] or row[0]}) "
                f"${abs(row[2]):.2f} {row[3]}"
            ),
            "similarity": 1.0,
        }
        for row in rows
    ]


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest):
    async with AsyncSessionLocal() as db:
        try:
            from langchain_core.messages import HumanMessage, AIMessage
            from app.agents.financial_advisor import (
                retrieve_context_node,
                analyze_spending_node,
                generate_advice_node,
            )

            history_messages = []
            for msg in (payload.history or []):
                if msg.role == "user":
                    history_messages.append(HumanMessage(content=msg.content))
                else:
                    history_messages.append(AIMessage(content=msg.content))

            initial_state = {
                "user_id": payload.user_id,
                "query": payload.query,
                "messages": history_messages,
                "retrieved_context": [],
                "analysis": "",
            }

            # Step 1: RAG retrieval (best-effort via OpenAI embeddings)
            rag_failed = False
            try:
                state = await retrieve_context_node(initial_state, db)
            except Exception as rag_err:
                logger.warning("RAG retrieval skipped (embeddings unavailable): %s", rag_err)
                # Rollback any aborted transaction so the session is usable again
                await db.rollback()
                state = {**initial_state}
                rag_failed = True

            # Step 2: Fallback to direct DB fetch when embeddings unavailable or returned nothing
            if rag_failed or not state.get("retrieved_context"):
                db_context = await fetch_recent_transactions(db, payload.user_id)
                state = {**state, "retrieved_context": db_context}
                logger.info(
                    "Using direct DB context: %d transactions for user %s",
                    len(db_context),
                    payload.user_id,
                )

            # Step 3: LangGraph analyze + advise nodes
            state = await analyze_spending_node(state)
            state = await generate_advice_node(state)

            last_ai_message = next(
                (
                    m.content
                    for m in reversed(state["messages"])
                    if hasattr(m, "content") and m.__class__.__name__ == "AIMessage"
                ),
                "I couldn't generate a response. Please try again.",
            )

            return ChatResponse(
                answer=last_ai_message,
                context_used=len(state["retrieved_context"]),
                analysis=state["analysis"],
            )
        except Exception as e:
            logger.error("AI chat error: %s", e, exc_info=True)
            raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")
