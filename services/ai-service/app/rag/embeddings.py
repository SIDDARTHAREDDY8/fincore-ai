from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from typing import List
from app.config import get_settings

settings = get_settings()
openai_client = AsyncOpenAI(api_key=settings.openai_api_key)


async def embed_text(text_content: str) -> List[float]:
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
    embedding = await embed_text(text_content)
    vector_str = "[" + ",".join(map(str, embedding)) + "]"

    await db.execute(
        text("""
            INSERT INTO transaction_embeddings (transaction_id, user_id, content, embedding)
            VALUES (:txn_id, :user_id, :content, :embedding::vector)
            ON CONFLICT (transaction_id) DO UPDATE
            SET content = EXCLUDED.content, embedding = EXCLUDED.embedding
        """),
        {"txn_id": transaction_id, "user_id": user_id, "content": text_content, "embedding": vector_str},
    )
    await db.commit()


async def similarity_search(
    db: AsyncSession,
    user_id: str,
    query: str,
    top_k: int = None,
) -> List[dict]:
    k = top_k or settings.rag_top_k
    query_embedding = await embed_text(query)
    vector_str = "[" + ",".join(map(str, query_embedding)) + "]"

    result = await db.execute(
        text("""
            SELECT transaction_id, content,
                   1 - (embedding <=> :query_vec::vector) AS similarity
            FROM transaction_embeddings
            WHERE user_id = :user_id
            ORDER BY embedding <=> :query_vec::vector
            LIMIT :k
        """),
        {"query_vec": vector_str, "user_id": user_id, "k": k},
    )
    return [{"transaction_id": row[0], "content": row[1], "similarity": row[2]} for row in result.fetchall()]
