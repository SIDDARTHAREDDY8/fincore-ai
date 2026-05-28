from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from pydantic import BaseModel
from typing import List, Optional
from app.agents.financial_advisor import advisor_graph
from app.config import get_settings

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

            # Inject db into retrieve_context_node via partial
            import functools
            from app.agents.financial_advisor import retrieve_context_node

            async def retrieve_with_db(state):
                return await retrieve_context_node(state, db)

            initial_state = {
                "user_id": payload.user_id,
                "query": payload.query,
                "messages": history_messages,
                "retrieved_context": [],
                "analysis": "",
            }

            # Manually run graph nodes (inject db dependency)
            state = await retrieve_with_db(initial_state)

            from app.agents.financial_advisor import analyze_spending_node, generate_advice_node
            state = await analyze_spending_node(state)
            state = await generate_advice_node(state)

            last_ai_message = next(
                (m.content for m in reversed(state["messages"]) if hasattr(m, "content") and m.__class__.__name__ == "AIMessage"),
                "I couldn't generate a response. Please try again.",
            )

            return ChatResponse(
                answer=last_ai_message,
                context_used=len(state["retrieved_context"]),
                analysis=state["analysis"],
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")
