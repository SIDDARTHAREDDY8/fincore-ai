"""
Unit tests for app/rag/embeddings.py

All tests mock OpenAI and SQLAlchemy — no network or DB required.
They verify the RAG pipeline logic: text formatting, embedding storage,
vector search with fallback to full-text search.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession

# conftest sets env vars before import
from app.services.kafka_consumer import transaction_to_text


# ─── Text formatting ────────────────────────────────────────────────────────
# The text format matters: it determines what gets embedded and what
# the model sees when doing similarity search.

class TestTransactionToText:
    def test_basic_format(self):
        txn = {
            "transaction_date": "2026-05-15",
            "merchant_name": "Starbucks",
            "description": "Coffee purchase",
            "amount": -8.50,
            "category": "food_dining",
            "payment_channel": "in store",
        }
        text = transaction_to_text(txn)
        assert "2026-05-15" in text
        assert "Starbucks" in text
        assert "8.50" in text
        assert "food_dining" in text
        assert "in store" in text

    def test_falls_back_to_description_when_no_merchant(self):
        txn = {
            "transaction_date": "2026-05-15",
            "merchant_name": None,
            "description": "Grocery Store",
            "amount": -52.40,
            "category": "shopping",
            "payment_channel": "other",
        }
        text = transaction_to_text(txn)
        assert "Grocery Store" in text

    def test_amount_is_absolute_value(self):
        """Negative amounts (expenses) should appear as positive in the text."""
        txn = {
            "transaction_date": "2026-01-01",
            "merchant_name": "Amazon",
            "description": "Amazon purchase",
            "amount": -199.99,
            "category": "shopping",
            "payment_channel": "online",
        }
        text = transaction_to_text(txn)
        assert "199.99" in text
        assert "-199.99" not in text


# ─── embed_text ─────────────────────────────────────────────────────────────

class TestEmbedText:
    async def test_returns_list_of_floats(self):
        fake_embedding = [0.1] * 1536

        with patch("app.rag.embeddings.openai_client") as mock_client:
            mock_client.embeddings.create = AsyncMock(
                return_value=MagicMock(
                    data=[MagicMock(embedding=fake_embedding)]
                )
            )
            from app.rag.embeddings import embed_text
            result = await embed_text("test query")

        assert isinstance(result, list)
        assert len(result) == 1536
        assert all(isinstance(v, float) for v in result)

    async def test_calls_correct_model(self):
        fake_embedding = [0.0] * 1536

        with patch("app.rag.embeddings.openai_client") as mock_client:
            mock_client.embeddings.create = AsyncMock(
                return_value=MagicMock(data=[MagicMock(embedding=fake_embedding)])
            )
            from app.rag.embeddings import embed_text
            from app.config import get_settings
            await embed_text("some text")
            call_kwargs = mock_client.embeddings.create.call_args.kwargs
            assert call_kwargs["model"] == get_settings().embedding_model


# ─── similarity_search fallback ─────────────────────────────────────────────

class TestSimilaritySearchFallback:
    async def test_falls_back_to_fulltext_when_no_embeddings(self):
        """
        If pgvector returns empty results (no embeddings stored), similarity_search
        must fall back to PostgreSQL full-text search and return results.
        """
        mock_db = AsyncMock(spec=AsyncSession)

        # Vector search returns empty list
        empty_result = MagicMock()
        empty_result.fetchall.return_value = []

        # FTS returns one document
        fts_row = ("Shell Gas Station", "Shell", -50.0, "USD", "transportation", "2026-05-01", 0.075)
        fts_result = MagicMock()
        fts_result.fetchall.return_value = [fts_row]

        # db.execute returns empty on first call (vector), FTS result on second
        mock_db.execute = AsyncMock(side_effect=[empty_result, fts_result])

        with patch("app.rag.embeddings.embed_text", AsyncMock(return_value=[0.0] * 1536)):
            from app.rag.embeddings import similarity_search
            results = await similarity_search(mock_db, "user-id-123", "gas expenses", top_k=5)

        assert len(results) > 0
        assert results[0]["method"] == "fulltext"

    async def test_vector_path_tags_method_as_vector(self):
        """When pgvector has results, each result is tagged method='vector'."""
        mock_db = AsyncMock(spec=AsyncSession)

        import uuid
        fake_txn_id = uuid.uuid4()
        vector_row = (fake_txn_id, "Starbucks $8.50 [food_dining]", 0.45)
        vector_result = MagicMock()
        vector_result.fetchall.return_value = [vector_row]
        mock_db.execute = AsyncMock(return_value=vector_result)

        with patch("app.rag.embeddings.embed_text", AsyncMock(return_value=[0.1] * 1536)):
            from app.rag.embeddings import similarity_search
            results = await similarity_search(mock_db, "user-id-123", "coffee")

        assert len(results) == 1
        assert results[0]["method"] == "vector"
        assert results[0]["similarity"] == pytest.approx(0.45)

    async def test_returns_empty_list_when_both_strategies_fail(self):
        """If both vector and FTS fail, return [] rather than raising."""
        mock_db = AsyncMock(spec=AsyncSession)
        mock_db.execute = AsyncMock(side_effect=Exception("DB is down"))
        mock_db.rollback = AsyncMock()

        with patch("app.rag.embeddings.embed_text", AsyncMock(return_value=[0.0] * 1536)):
            from app.rag.embeddings import similarity_search
            results = await similarity_search(mock_db, "user-id-123", "anything")

        assert results == []
