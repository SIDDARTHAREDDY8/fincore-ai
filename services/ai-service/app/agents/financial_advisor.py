"""
LangGraph multi-step financial advisor agent.

Graph:
  user_query → retrieve_context → analyze_spending → generate_advice → respond

Each node is a pure function; state flows through TypedDict.
"""
from typing import TypedDict, List, Annotated
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from app.rag.embeddings import similarity_search
from app.config import get_settings

settings = get_settings()

llm = ChatAnthropic(
    model=settings.claude_model,
    api_key=settings.anthropic_api_key,
    max_tokens=settings.max_tokens,
)

SYSTEM_PROMPT = """You are FinCore AI, a professional financial advisor embedded in a secure banking platform.
You analyze real transaction data to provide personalized, actionable financial advice.

Guidelines:
- Be specific — reference actual transactions and amounts from the context provided
- Be empathetic but direct about financial concerns
- Suggest concrete next steps
- Never fabricate transaction data; only reference what is in the context
- Format monetary values clearly (e.g., $1,234.56)
- Keep advice practical and achievable
"""


class AgentState(TypedDict):
    user_id: str
    query: str
    messages: Annotated[List, add_messages]
    retrieved_context: List[dict]
    analysis: str


async def retrieve_context_node(state: AgentState, db) -> AgentState:
    context = await similarity_search(db, state["user_id"], state["query"])
    return {**state, "retrieved_context": context}


def format_context(retrieved: List[dict]) -> str:
    if not retrieved:
        return "No relevant transaction history found."
    lines = ["Relevant transaction history:"]
    for item in retrieved:
        lines.append(f"- {item['content']} (relevance: {item['similarity']:.2f})")
    return "\n".join(lines)


async def analyze_spending_node(state: AgentState) -> AgentState:
    context_str = format_context(state["retrieved_context"])

    analysis_prompt = f"""Based on the following transaction context, analyze the user's spending patterns relevant to their question.

{context_str}

User question: {state['query']}

Provide a concise analysis (2-3 sentences) identifying key patterns."""

    response = await llm.ainvoke([HumanMessage(content=analysis_prompt)])
    return {**state, "analysis": response.content}


async def generate_advice_node(state: AgentState) -> AgentState:
    context_str = format_context(state["retrieved_context"])

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        *state["messages"],
        HumanMessage(content=f"""
Transaction Context:
{context_str}

Spending Analysis:
{state['analysis']}

Please provide personalized financial advice addressing: {state['query']}
"""),
    ]

    response = await llm.ainvoke(messages)
    new_messages = state["messages"] + [
        HumanMessage(content=state["query"]),
        AIMessage(content=response.content),
    ]
    return {**state, "messages": new_messages}


def build_advisor_graph():
    workflow = StateGraph(AgentState)

    workflow.add_node("retrieve_context", retrieve_context_node)
    workflow.add_node("analyze_spending", analyze_spending_node)
    workflow.add_node("generate_advice", generate_advice_node)

    workflow.set_entry_point("retrieve_context")
    workflow.add_edge("retrieve_context", "analyze_spending")
    workflow.add_edge("analyze_spending", "generate_advice")
    workflow.add_edge("generate_advice", END)

    return workflow.compile()


advisor_graph = build_advisor_graph()
