import pytest
from unittest.mock import AsyncMock, patch, MagicMock


MOCK_PROCESS_RESULT = {
    "raw_text": "John Smith (Landlord) and Jane Doe (Tenant). Case No. LC-2024-001. Date: January 15, 2024.",
    "cleaned_text": "John Smith (Landlord) and Jane Doe (Tenant). Case No. LC-2024-001. Date: January 15, 2024.",
    "structured_fields": {
        "document_type": "lease_agreement",
        "parties": ["John Smith", "Jane Doe"],
        "dates": [{"date": "January 15, 2024", "type": "full_date", "context": "..."}],
        "case_numbers": ["LC-2024-001"],
        "key_clauses": [],
        "summary": "Lease agreement between John Smith and Jane Doe.",
    },
    "page_count": 2,
    "avg_confidence": 0.93,
    "errors": [],
}

MOCK_CHUNKS = [
    {
        "id": "chunk-001",
        "document_id": "doc-001",
        "chunk_index": 0,
        "content": "John Smith (Landlord) and Jane Doe (Tenant). Case No. LC-2024-001.",
        "page_number": 1,
        "section": "PARTIES",
        "token_count": 17,
        "metadata": {},
    }
]

MOCK_EVIDENCE = [
    {
        "evidence_id": "EVD-001",
        "document_id": "doc-001",
        "document_name": "lease.pdf",
        "page_number": 1,
        "chunk_text": "John Smith (Landlord) and Jane Doe (Tenant).",
        "relevance_score": 0.92,
        "section": "PARTIES",
    }
]

MOCK_DRAFT_CONTENT = """INTERNAL CASE MEMO
==================
Case Reference: LC-2024-001
Date Prepared: May 15, 2024
Prepared By: AI Draft System

1. PARTIES INVOLVED
   John Smith (Landlord) [EVD-001]
   Jane Doe (Tenant) [EVD-001]

EVIDENCE APPENDIX
   [EVD-001]: lease.pdf, Page 1
"""


class TestDocumentGraph:
    """Tests for the document processing graph."""

    @pytest.mark.asyncio
    async def test_document_graph_runs_successfully(self, tmp_upload_dir):
        """Full document graph should run and return completed status."""
        from graphs.document_graph import run_document_processing

        test_file = tmp_upload_dir / "graph_test.pdf"
        test_file.write_bytes(b"%PDF fake content")

        with patch("graphs.nodes.process_document", new=AsyncMock(return_value=MOCK_PROCESS_RESULT)):
            with patch("graphs.nodes.chunk_text", return_value=MOCK_CHUNKS):
                with patch("graphs.nodes.index_chunks", new=AsyncMock(return_value=1)):
                    result = await run_document_processing("doc-001", str(test_file))

        assert result["processing_status"] == "completed"

    @pytest.mark.asyncio
    async def test_document_graph_extracts_text(self, tmp_upload_dir):
        """Graph should populate raw_text and cleaned_text in state."""
        from graphs.document_graph import run_document_processing

        test_file = tmp_upload_dir / "extract_test.pdf"
        test_file.write_bytes(b"%PDF fake")

        with patch("graphs.nodes.process_document", new=AsyncMock(return_value=MOCK_PROCESS_RESULT)):
            with patch("graphs.nodes.chunk_text", return_value=MOCK_CHUNKS):
                with patch("graphs.nodes.index_chunks", new=AsyncMock(return_value=1)):
                    result = await run_document_processing("doc-002", str(test_file))

        assert result["raw_text"] != ""
        assert result["cleaned_text"] != ""

    @pytest.mark.asyncio
    async def test_document_graph_creates_chunks(self, tmp_upload_dir):
        """Graph should produce chunks in final state."""
        from graphs.document_graph import run_document_processing

        test_file = tmp_upload_dir / "chunks_test.pdf"
        test_file.write_bytes(b"%PDF fake")

        with patch("graphs.nodes.process_document", new=AsyncMock(return_value=MOCK_PROCESS_RESULT)):
            with patch("graphs.nodes.chunk_text", return_value=MOCK_CHUNKS):
                with patch("graphs.nodes.index_chunks", new=AsyncMock(return_value=1)):
                    result = await run_document_processing("doc-003", str(test_file))

        assert len(result["chunks"]) == len(MOCK_CHUNKS)

    @pytest.mark.asyncio
    async def test_document_graph_handles_extraction_error(self, tmp_upload_dir):
        """If extraction fails, graph should complete with errors list."""
        from graphs.document_graph import run_document_processing

        test_file = tmp_upload_dir / "error_test.pdf"
        test_file.write_bytes(b"%PDF fake")

        with patch("graphs.nodes.process_document", new=AsyncMock(side_effect=RuntimeError("OCR failed"))):
            result = await run_document_processing("doc-004", str(test_file))

        assert isinstance(result.get("errors", []), list)

    @pytest.mark.asyncio
    async def test_document_graph_stores_structured_fields(self, tmp_upload_dir):
        """Structured fields should be present in final state."""
        from graphs.document_graph import run_document_processing

        test_file = tmp_upload_dir / "fields_test.pdf"
        test_file.write_bytes(b"%PDF fake")

        with patch("graphs.nodes.process_document", new=AsyncMock(return_value=MOCK_PROCESS_RESULT)):
            with patch("graphs.nodes.chunk_text", return_value=MOCK_CHUNKS):
                with patch("graphs.nodes.index_chunks", new=AsyncMock(return_value=1)):
                    result = await run_document_processing("doc-005", str(test_file))

        sf = result.get("structured_fields", {})
        assert sf.get("document_type") == "lease_agreement"

    @pytest.mark.asyncio
    async def test_document_graph_detects_file_type(self, tmp_upload_dir):
        """file_type should be set to .pdf in final state."""
        from graphs.document_graph import run_document_processing

        test_file = tmp_upload_dir / "type_test.pdf"
        test_file.write_bytes(b"%PDF fake")

        with patch("graphs.nodes.process_document", new=AsyncMock(return_value=MOCK_PROCESS_RESULT)):
            with patch("graphs.nodes.chunk_text", return_value=MOCK_CHUNKS):
                with patch("graphs.nodes.index_chunks", new=AsyncMock(return_value=1)):
                    result = await run_document_processing("doc-006", str(test_file))

        assert result["file_type"] == ".pdf"


class TestDraftGraph:
    """Tests for the draft generation graph."""

    @pytest.mark.asyncio
    async def test_draft_graph_runs_successfully(self):
        """Full draft graph should complete with 'completed' status."""
        from graphs.draft_graph import run_draft_generation

        mock_llm_response = MagicMock()
        mock_llm_response.content = MOCK_DRAFT_CONTENT

        with patch("graphs.nodes.get_active_patterns", new=AsyncMock(return_value=[])):
            with patch("graphs.nodes.retrieve_evidence", new=AsyncMock(return_value=MOCK_EVIDENCE)):
                with patch("services.draft_generator.DraftGenerator._get_llm") as mock_llm_getter:
                    mock_llm = AsyncMock()
                    mock_llm.ainvoke = AsyncMock(return_value=mock_llm_response)
                    mock_llm_getter.return_value = mock_llm

                    result = await run_draft_generation(["doc-001"], "parties and dates")

        assert result.get("generation_status") in ("completed", "generated")

    @pytest.mark.asyncio
    async def test_draft_graph_no_evidence_stops_gracefully(self):
        """With no evidence, graph should stop at insufficient_evidence."""
        from graphs.draft_graph import run_draft_generation

        with patch("graphs.nodes.get_active_patterns", new=AsyncMock(return_value=[])):
            with patch("graphs.nodes.retrieve_evidence", new=AsyncMock(return_value=[])):
                result = await run_draft_generation(["doc-001"])

        assert result.get("generation_status") == "insufficient_evidence"
        assert result.get("draft_content", "") == ""

    @pytest.mark.asyncio
    async def test_draft_graph_loads_patterns(self):
        """Patterns should appear in final state learned_patterns field."""
        from graphs.draft_graph import run_draft_generation

        patterns = [{"id": "p-001", "instruction": "Include deadlines", "status": "active"}]

        mock_llm_response = MagicMock()
        mock_llm_response.content = MOCK_DRAFT_CONTENT

        with patch("graphs.nodes.get_active_patterns", new=AsyncMock(return_value=patterns)):
            with patch("graphs.nodes.retrieve_evidence", new=AsyncMock(return_value=MOCK_EVIDENCE)):
                with patch("services.draft_generator.DraftGenerator._get_llm") as mock_llm_getter:
                    mock_llm = AsyncMock()
                    mock_llm.ainvoke = AsyncMock(return_value=mock_llm_response)
                    mock_llm_getter.return_value = mock_llm

                    result = await run_draft_generation(["doc-001"])

        assert result.get("learned_patterns") == patterns

    @pytest.mark.asyncio
    async def test_draft_graph_produces_content(self):
        """draft_content should be non-empty on success."""
        from graphs.draft_graph import run_draft_generation

        mock_llm_response = MagicMock()
        mock_llm_response.content = MOCK_DRAFT_CONTENT

        with patch("graphs.nodes.get_active_patterns", new=AsyncMock(return_value=[])):
            with patch("graphs.nodes.retrieve_evidence", new=AsyncMock(return_value=MOCK_EVIDENCE)):
                with patch("services.draft_generator.DraftGenerator._get_llm") as mock_llm_getter:
                    mock_llm = AsyncMock()
                    mock_llm.ainvoke = AsyncMock(return_value=mock_llm_response)
                    mock_llm_getter.return_value = mock_llm

                    result = await run_draft_generation(["doc-001"])

        assert result.get("draft_content", "") != ""
