import sys
import uuid
import types
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

_chromadb_stub = types.ModuleType("chromadb")
_chromadb_stub.PersistentClient = MagicMock
_chromadb_stub.Settings = MagicMock
_chromadb_config_stub = types.ModuleType("chromadb.config")
_chromadb_config_stub.Settings = MagicMock
sys.modules.setdefault("chromadb", _chromadb_stub)
sys.modules.setdefault("chromadb.config", _chromadb_config_stub)

from services.retriever import EvidenceRetriever, retrieve_evidence, format_evidence_context


MOCK_VECTOR_RESULTS = [
    {
        "chunk_id": str(uuid.uuid4()),
        "content": "John Smith is the Landlord under the lease agreement [EVD-001].",
        "metadata": {
            "document_id": "doc-001",
            "page_number": 1,
            "section": "PARTIES",
            "token_count": 15,
        },
        "score": 0.92,
    },
    {
        "chunk_id": str(uuid.uuid4()),
        "content": "The lease term commences February 1, 2024 and terminates January 31, 2025.",
        "metadata": {
            "document_id": "doc-001",
            "page_number": 2,
            "section": "TERM",
            "token_count": 18,
        },
        "score": 0.87,
    },
    {
        "chunk_id": str(uuid.uuid4()),
        "content": "Monthly rent of $2,500 is due on the first of each month.",
        "metadata": {
            "document_id": "doc-001",
            "page_number": 3,
            "section": "RENT",
            "token_count": 14,
        },
        "score": 0.25,  
    },
]


class TestEvidenceRetriever:
    """Tests for the EvidenceRetriever class."""

    @pytest.mark.asyncio
    async def test_retrieve_returns_list(self):
        """retrieve() should return a list."""
        retriever = EvidenceRetriever()
        with patch("services.retriever.search_similar", new=AsyncMock(return_value=[])):
            result = await retriever.retrieve("test query")
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_retrieve_filters_low_score(self):
        """Results with score < 0.3 should be filtered out (unless all are low)."""
        retriever = EvidenceRetriever()
        with patch("services.retriever.search_similar", new=AsyncMock(return_value=MOCK_VECTOR_RESULTS)):
            with patch.object(retriever, "_get_document_name", new=AsyncMock(return_value="test.pdf")):
                result = await retriever.retrieve("parties and dates", top_k=5)

        scores = [r["relevance_score"] for r in result]
        assert any(s >= 0.5 for s in scores)

    @pytest.mark.asyncio
    async def test_retrieve_respects_top_k(self):
        """retrieve() should return at most top_k items."""
        retriever = EvidenceRetriever()
        with patch("services.retriever.search_similar", new=AsyncMock(return_value=MOCK_VECTOR_RESULTS)):
            with patch.object(retriever, "_get_document_name", new=AsyncMock(return_value="test.pdf")):
                result = await retriever.retrieve("test", top_k=2)

        assert len(result) <= 2

    @pytest.mark.asyncio
    async def test_retrieve_evidence_ids_formatted(self):
        """Each evidence item should have an EVD-XXX evidence_id."""
        retriever = EvidenceRetriever()
        with patch("services.retriever.search_similar", new=AsyncMock(return_value=MOCK_VECTOR_RESULTS[:2])):
            with patch.object(retriever, "_get_document_name", new=AsyncMock(return_value="lease.pdf")):
                result = await retriever.retrieve("parties", top_k=5)

        for ev in result:
            assert ev["evidence_id"].startswith("EVD-")
            assert len(ev["evidence_id"]) == 7

    @pytest.mark.asyncio
    async def test_retrieve_evidence_has_required_fields(self):
        """Each evidence item must have all required fields."""
        retriever = EvidenceRetriever()
        with patch("services.retriever.search_similar", new=AsyncMock(return_value=MOCK_VECTOR_RESULTS[:1])):
            with patch.object(retriever, "_get_document_name", new=AsyncMock(return_value="lease.pdf")):
                result = await retriever.retrieve("parties", top_k=5)

        for ev in result:
            assert "evidence_id" in ev
            assert "document_id" in ev
            assert "document_name" in ev
            assert "chunk_text" in ev
            assert "relevance_score" in ev

    @pytest.mark.asyncio
    async def test_retrieve_empty_vector_store(self):
        """Should return empty list when vector store has no results."""
        retriever = EvidenceRetriever()
        with patch("services.retriever.search_similar", new=AsyncMock(return_value=[])):
            result = await retriever.retrieve("test query")
        assert result == []

    @pytest.mark.asyncio
    async def test_retrieve_sorted_by_score(self):
        """Evidence items should be sorted by relevance_score descending."""
        retriever = EvidenceRetriever()
        with patch("services.retriever.search_similar", new=AsyncMock(return_value=MOCK_VECTOR_RESULTS)):
            with patch.object(retriever, "_get_document_name", new=AsyncMock(return_value="doc.pdf")):
                result = await retriever.retrieve("test", top_k=10)

        scores = [r["relevance_score"] for r in result]
        assert scores == sorted(scores, reverse=True)

    @pytest.mark.asyncio
    async def test_get_document_name_not_found(self):
        """Should return 'Unknown Document' when document not found in DB."""
        retriever = EvidenceRetriever()
        with patch("services.retriever.execute_query", new=AsyncMock(return_value=[])):
            name = await retriever._get_document_name("nonexistent-id")
        assert name == "Unknown Document"

    @pytest.mark.asyncio
    async def test_get_document_name_found(self):
        """Should return the document filename from DB."""
        retriever = EvidenceRetriever()
        with patch(
            "services.retriever.execute_query",
            new=AsyncMock(return_value=[{"filename": "lease_2024.pdf"}]),
        ):
            name = await retriever._get_document_name("doc-001")
        assert name == "lease_2024.pdf"


class TestFormatEvidenceContext:
    """Tests for the context formatter."""

    def test_format_empty_evidence(self):
        retriever = EvidenceRetriever()
        result = retriever.format_evidence_context([])
        assert "No evidence available" in result

    def test_format_with_evidence(self):
        retriever = EvidenceRetriever()
        evidence = [
            {
                "evidence_id": "EVD-001",
                "document_name": "lease.pdf",
                "page_number": 1,
                "chunk_text": "John Smith is the Landlord.",
                "relevance_score": 0.92,
            }
        ]
        result = retriever.format_evidence_context(evidence)
        assert "[EVD-001]" in result
        assert "lease.pdf" in result
        assert "John Smith is the Landlord." in result
        assert "=== EVIDENCE ===" in result

    def test_format_includes_all_items(self):
        retriever = EvidenceRetriever()
        evidence = [
            {
                "evidence_id": f"EVD-{i:03d}",
                "document_name": f"doc{i}.pdf",
                "page_number": i,
                "chunk_text": f"Content {i}",
                "relevance_score": 0.9 - i * 0.1,
            }
            for i in range(1, 4)
        ]
        result = retriever.format_evidence_context(evidence)
        for i in range(1, 4):
            assert f"EVD-{i:03d}" in result

    def test_format_no_page_number(self):
        """Should not error when page_number is None."""
        retriever = EvidenceRetriever()
        evidence = [
            {
                "evidence_id": "EVD-001",
                "document_name": "scan.pdf",
                "page_number": None,
                "chunk_text": "Some text.",
                "relevance_score": 0.8,
            }
        ]
        result = retriever.format_evidence_context(evidence)
        assert "[EVD-001]" in result
        assert "Page None" not in result
