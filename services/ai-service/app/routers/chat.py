"""
Chat router — invokes the LangGraph financial advisor graph.

Returns execution_trace (per-node ms) and retrieved_docs (first 5 context
documents) so the frontend can display the full pipeline execution trace
and prove the RAG retrieval is working against real data.
"""
import logging
from fastapi import APIRouter, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from app.agents.financial_advisor import build_advisor_graph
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
    retrieval_method: str                  # "vector" | "fulltext" | "none"
    execution_trace: List[Dict[str, Any]] = []  # [{node, ms, docs, method, model, chars}, ...]
    retrieved_docs: List[Dict[str, Any]] = []   # first 5 retrieved context docs for UI display


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest):
    async with AsyncSessionLocal() as db:
        try:
            from langchain_core.messages import HumanMessage, AIMessage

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
                "retrieval_method": "none",
                "execution_trace": [],
            }

            graph = build_advisor_graph(db)

            logger.info(
                "[LangGraph] invoking advisor graph for user=%s query=%r",
                payload.user_id, payload.query
            )

            final_state = await graph.ainvoke(initial_state)

            # ── Retrieval method ──────────────────────────────────────────
            retrieval_method = "none"
            if final_state.get("retrieved_context"):
                methods = {r.get("method") for r in final_state["retrieved_context"]}
                if "vector" in methods:
                    retrieval_method = "vector"
                elif "fulltext" in methods:
                    retrieval_method = "fulltext"

            execution_trace = final_state.get("execution_trace", [])
            total_ms = sum(s.get("ms", 0) for s in execution_trace)

            logger.info(
                "[LangGraph] complete — context=%d retrieval=%s total_ms=%d",
                len(final_state.get("retrieved_context", [])),
                retrieval_method,
                total_ms,
            )

            # ── Extract the final AI answer ───────────────────────────────
            last_ai_message = next(
                (
                    m.content
                    for m in reversed(final_state["messages"])
                    if hasattr(m, "content") and m.__class__.__name__ == "AIMessage"
                ),
                "I couldn't generate a response. Please try again.",
            )

            # ── First 5 retrieved docs for UI display ─────────────────────
            retrieved_docs = [
                {
                    "content": r.get("content", ""),
                    "similarity": round(float(r.get("similarity", 0)), 4),
                    "method": r.get("method", ""),
                }
                for r in final_state.get("retrieved_context", [])[:5]
            ]

            return ChatResponse(
                answer=last_ai_message,
                context_used=len(final_state.get("retrieved_context", [])),
                analysis=final_state.get("analysis", ""),
                retrieval_method=retrieval_method,
                execution_trace=execution_trace,
                retrieved_docs=retrieved_docs,
            )

        except Exception as e:
            logger.error("[LangGraph] graph invocation failed: %s", e, exc_info=True)
            raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")
