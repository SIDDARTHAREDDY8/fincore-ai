"""
RAG retrieval pipeline.

Primary strategy:   pgvector cosine similarity on OpenAI text-embedding-3-small
                    True semantic search — "coffee" matches Starbucks, "rideshare"
                    matches Uber/Lyft even without exact keyword overlap.

Fallback strategy:  PostgreSQL full-text search (ts_rank)
                    Lexical RAG — "gas expenses" retrieves Shell + BP transactions,
                    "subscriptions" retrieves Netflix + Spotify, etc.
                    Still meaningfully better than "last N by date" because the
                    retrieved set is shaped by the user's actual question.

Both strategies are "Retrieval-Augmented Generation" — they just differ in how
they measure relevance. Vector similarity is semantic; FTS is lexical.
"""
import logging
from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from typing import List
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
openai_client = AsyncOpenAI(api_key=settings.openai_api_key)


# ─── Primary: OpenAI embeddings → pgvector ────────────────────────────────

async def embed_text(text_content: str) -> List[float]:
    """Embed text using OpenAI text-embedding-3-small (1536 dims)."""
    response = await openai_client.embeddings.create(
        input=text_content,
        model=settings.embedding_model,
    )
    return response.data[0].embedding


async def upsert_transaction_embedding(
    db: AsyncSession,
    transaction_id: str,
    user_id: str,
    text_content: str,
) -> None:
    """
    Store a transaction embedding in pgvector.
    Called by the Kafka consumer as new transactions arrive — this is what
    makes the RAG pipeline live: every new transaction becomes searchable
    the moment it's ingested via Kafka.
    """
    embedding = await embed_text(text_content)
    vector_str = "[" + ",".join(map(str, embedding)) + "]"

    # Use CAST(:param AS vector) not :param::vector — asyncpg misparses the :: cast operator
    await db.execute(
        text("""
            INSERT INTO transaction_embeddings (transaction_id, user_id, content, embedding)
            VALUES (:txn_id, :user_id, :content, CAST(:embedding AS vector))
            ON CONFLICT (transaction_id) DO UPDATE
            SET content = EXCLUDED.content, embedding = EXCLUDED.embedding
        """),
        {"txn_id": transaction_id, "user_id": user_id, "content": text_content, "embedding": vector_str},
    )
    await db.commit()


async def _vector_similarity_search(
    db: AsyncSession,
    user_id: str,
    query: str,
    top_k: int,
) -> List[dict]:
    """
    Semantic retrieval: embed the query, then find the k nearest transactions
    in embedding space using cosine distance (<=> operator in pgvector).

    This finds semantically related transactions even without keyword overlap:
    - Query "dining out" matches merchant "Chipotle Mexican Grill"
    - Query "monthly subscriptions" matches "Netflix", "Spotify", "PlayStation"
    - Query "impulse shopping" matches high-value single Amazon/Apple purchases
    """
    query_embedding = await embed_text(query)
    vector_str = "[" + ",".join(map(str, query_embedding)) + "]"

    # Use CAST(:param AS vector) instead of :param::vector to avoid asyncpg
    # parameter-parsing ambiguity with the :: cast operator.
    result = await db.execute(
        text("""
            SELECT
                transaction_id,
                content,
                1 - (embedding <=> CAST(:query_vec AS vector)) AS similarity
            FROM transaction_embeddings
            WHERE user_id = :user_id
            ORDER BY embedding <=> CAST(:query_vec AS vector)
            LIMIT :k
        """),
        {"query_vec": vector_str, "user_id": user_id, "k": top_k},
    )
    rows = result.fetchall()
    return [{"transaction_id": str(row[0]), "content": row[1], "similarity": float(row[2])} for row in rows]


# ─── Fallback: PostgreSQL full-text search ────────────────────────────────

async def _fulltext_search(
    db: AsyncSession,
    user_id: str,
    query: str,
    top_k: int,
) -> List[dict]:
    """
    Lexical RAG using PostgreSQL's built-in full-text search.

    ts_rank scores transactions by how well their description/merchant/category
    matches the user's query terms, with stemming and stop-word removal.

    Examples of what this enables:
      "gas expenses"     → Shell Gas Station, BP Gas Station (score > 0)
      "coffee"           → Starbucks (via 'coffee' in category context)
      "food dining"      → all food_dining category transactions
      "streaming"        → Netflix, Spotify, YouTube Premium
      "amazon"           → Amazon transactions specifically

    Transactions with zero FTS relevance fall back to recency ordering,
    so the result set is always populated.
    """
    result = await db.execute(
        text("""
            SELECT
                t.description,
                t.merchant_name,
                t.amount,
                t.currency,
                CAST(t.category AS TEXT) as category,
                t.transaction_date,
                ts_rank(
                    to_tsvector('english',
                        COALESCE(t.description, '') || ' ' ||
                        COALESCE(t.merchant_name, '') || ' ' ||
                        CAST(t.category AS TEXT)
                    ),
                    plainto_tsquery('english', :query)
                ) as fts_score
            FROM transactions t
            JOIN accounts a ON t.account_id = a.id
            WHERE a.user_id = :user_id
              AND t.amount < 0
            ORDER BY fts_score DESC, t.transaction_date DESC
            LIMIT :limit
        """),
        {"user_id": user_id, "query": query, "limit": top_k},
    )
    rows = result.fetchall()
    return [
        {
            "content": (
                f"{row[5]} | {row[4].replace('_', ' ')} | "
                f"{row[0]} ({row[1] or row[0]}) "
                f"${abs(float(row[2])):.2f} {row[3]}"
            ),
            "similarity": float(row[6]),   # FTS rank score (0.0 = no keyword match)
        }
        for row in rows
    ]


# ─── Public interface ─────────────────────────────────────────────────────

async def similarity_search(
    db: AsyncSession,
    user_id: str,
    query: str,
    top_k: int = None,
) -> List[dict]:
    """
    Unified retrieval entry point called by the LangGraph retrieve node.

    Strategy order:
    1. pgvector semantic search  (requires OpenAI API credits + stored embeddings)
    2. PostgreSQL full-text search  (always available, query-relevant)

    The calling code in chat.py receives the retrieval method name so the UI
    can show users exactly how their transactions were retrieved.
    """
    k = top_k or settings.rag_top_k

    # ── Attempt 1: vector similarity (true semantic RAG) ──
    try:
        results = await _vector_similarity_search(db, user_id, query, k)
        if results:
            logger.info(
                "[RAG:vector] user=%s query=%r retrieved=%d (top similarity=%.3f)",
                user_id, query, len(results), results[0]["similarity"],
            )
            # Tag method on each result for the UI
            for r in results:
                r["method"] = "vector"
            return results
        logger.info("[RAG:vector] user=%s — no embeddings stored yet, falling back", user_id)
    except Exception as e:
        logger.warning("[RAG:vector] unavailable (%s), falling back to full-text search", e)
        await db.rollback()

    # ── Attempt 2: PostgreSQL full-text search (lexical RAG) ──
    try:
        results = await _fulltext_search(db, user_id, query, k)
        if results:
            logger.info(
                "[RAG:fulltext] user=%s query=%r retrieved=%d (top fts_score=%.4f)",
                user_id, query, len(results), results[0]["similarity"],
            )
            for r in results:
                r["method"] = "fulltext"
            return results
    except Exception as e:
        logger.warning("[RAG:fulltext] failed (%s)", e)
        await db.rollback()

    logger.warning("[RAG] all retrieval strategies failed for user=%s", user_id)
    return []
