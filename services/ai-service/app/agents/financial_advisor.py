"""
LangGraph Financial Advisor Agent.

Graph:  retrieve_context → analyze_spending → generate_advice → END

Each node records its own wall-clock duration. The execution_trace list
is committed to AgentState after every node so the chat router can return
real per-step timing to the frontend — making the pipeline visible.
"""
import time
from typing import TypedDict, List, Annotated
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from sqlalchemy.ext.asyncio import AsyncSession
from app.rag.embeddings import similarity_search
from app.config import get_settings
import logging

logger = logging.getLogger(__name__)
settings = get_settings()

llm = ChatAnthropic(
    model=settings.claude_model,
    api_key=settings.anthropic_api_key,
    max_tokens=settings.max_tokens,
)

SYSTEM_PROMPT = """You are FinCore AI, a professional financial advisor embedded in a secure banking platform.
You analyze real transaction data to provide personalized, actionable financial advice.

Guidelines:
- Be specific — reference actual merchants, dates, and dollar amounts from the context
- Be empathetic but direct about financial concerns
- Suggest concrete, numbered next steps with estimated savings
- NEVER fabricate transaction data; only reference what is in the context
- Format monetary values clearly (e.g., $1,234.56)
- Use markdown formatting: headers, bullet lists, tables where appropriate
- Do not use emojis in your response
- End with an offer to dig deeper into a specific category
"""


class AgentState(TypedDict):
    user_id: str
    query: str
    messages: Annotated[List, add_messages]
    retrieved_context: List[dict]    # Set by retrieve_context node
    analysis: str                    # Set by analyze_spending node
    retrieval_method: str            # "vector" | "fulltext" | "none"
    execution_trace: List[dict]      # Per-node timing — [{node, ms, ...}, ...]


def format_context(retrieved: List[dict]) -> str:
    if not retrieved:
        return "No relevant transaction history found."
    lines = ["Relevant transaction history (retrieved by semantic search):"]
    for item in retrieved:
        score_str = f" [relevance: {item['similarity']:.3f}]" if item.get("similarity") else ""
        lines.append(f"- {item['content']}{score_str}")
    return "\n".join(lines)


# ─── Node implementations ──────────────────────────────────────────────────

async def _retrieve_context(state: AgentState, db: AsyncSession) -> AgentState:
    """
    RAG retrieval node.
    Primary:  pgvector cosine similarity on OpenAI embeddings (semantic)
    Fallback: PostgreSQL full-text search (lexical)
    Records ms elapsed so the frontend execution trace shows real timing.
    """
    t0 = time.monotonic()
    context = await similarity_search(db, state["user_id"], state["query"])
    elapsed_ms = round((time.monotonic() - t0) * 1000)

    # Determine which retrieval strategy actually ran
    method = "none"
    if context:
        methods = {r.get("method") for r in context}
        if "vector" in methods:
            method = "vector"
        elif "fulltext" in methods:
            method = "fulltext"

    logger.info(
        "[LangGraph:retrieve_context] user=%s query=%r retrieved=%d via %s (%dms)",
        state["user_id"], state["query"], len(context), method, elapsed_ms,
    )

    trace = list(state.get("execution_trace", []))
    trace.append({
        "node": "retrieve_context",
        "method": method,
        "docs": len(context),
        "ms": elapsed_ms,
    })

    return {
        **state,
        "retrieved_context": context,
        "retrieval_method": method,
        "execution_trace": trace,
    }


async def _analyze_spending(state: AgentState) -> AgentState:
    """
    Analysis node — first LLM call.
    Produces a concise pattern analysis the advice node builds upon.
    Two separate LLM calls (analyze → advise) force a reasoning step before
    generating advice, reducing hallucination on the final answer.
    """
    t0 = time.monotonic()
    context_str = format_context(state["retrieved_context"])

    prompt = f"""You are analyzing a user's personal finance data.

Retrieved context ({state['retrieval_method']} retrieval, {len(state['retrieved_context'])} transactions):
{context_str}

User question: {state['query']}

Produce a concise 2-4 sentence spending pattern analysis that identifies:
- The dominant spending pattern relevant to the question
- Any notable merchant frequency or amount anomalies
- A single most impactful area for improvement

Be specific with numbers. Do not give advice yet — only analysis."""

    response = await llm.ainvoke([HumanMessage(content=prompt)])
    elapsed_ms = round((time.monotonic() - t0) * 1000)

    logger.info(
        "[LangGraph:analyze_spending] analysis_length=%d (%dms)",
        len(response.content), elapsed_ms,
    )

    trace = list(state.get("execution_trace", []))
    trace.append({
        "node": "analyze_spending",
        "model": settings.claude_model,
        "chars": len(response.content),
        "ms": elapsed_ms,
    })

    return {**state, "analysis": response.content, "execution_trace": trace}


async def _generate_advice(state: AgentState) -> AgentState:
    """
    Advice node — second LLM call.
    Claude receives BOTH the raw retrieved transactions AND the prior analysis.
    Two layers of grounding: raw data + intermediate reasoning.
    """
    t0 = time.monotonic()
    context_str = format_context(state["retrieved_context"])

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        *state["messages"],
        HumanMessage(content=f"""
Transaction Context ({state['retrieval_method']} retrieval, {len(state['retrieved_context'])} transactions):
{context_str}

Spending Pattern Analysis (from previous reasoning step):
{state['analysis']}

Now provide detailed, personalized financial advice addressing: {state['query']}
Reference specific merchants and amounts from the context above.
"""),
    ]

    response = await llm.ainvoke(messages)
    elapsed_ms = round((time.monotonic() - t0) * 1000)

    logger.info(
        "[LangGraph:generate_advice] answer_length=%d (%dms)",
        len(response.content), elapsed_ms,
    )

    trace = list(state.get("execution_trace", []))
    trace.append({
        "node": "generate_advice",
        "model": settings.claude_model,
        "chars": len(response.content),
        "ms": elapsed_ms,
    })

    new_messages = state["messages"] + [
        HumanMessage(content=state["query"]),
        AIMessage(content=response.content),
    ]
    return {**state, "messages": new_messages, "execution_trace": trace}


# ─── Graph factory ─────────────────────────────────────────────────────────

def build_advisor_graph(db: AsyncSession):
    """
    Returns a compiled LangGraph StateGraph with the DB session injected
    via closure into the retrieve node.

    Built per-request because:
    1. Each request needs its own AsyncSession (not thread-safe to share)
    2. Closures are the correct LangGraph pattern for injecting async dependencies
    3. StateGraph.compile() is fast — no I/O happens here
    """

    async def retrieve_node(state: AgentState) -> AgentState:
        return await _retrieve_context(state, db)

    workflow = StateGraph(AgentState)
    workflow.add_node("retrieve_context", retrieve_node)
    workflow.add_node("analyze_spending", _analyze_spending)
    workflow.add_node("generate_advice", _generate_advice)

    workflow.set_entry_point("retrieve_context")
    workflow.add_edge("retrieve_context", "analyze_spending")
    workflow.add_edge("analyze_spending", "generate_advice")
    workflow.add_edge("generate_advice", END)

    return workflow.compile()
