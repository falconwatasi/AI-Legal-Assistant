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

from services.draft_generator import DraftGenerator, generate_draft
from core.exceptions import DraftGenerationError


MOCK_EVIDENCE = [
    {
        "evidence_id": "EVD-001",
        "document_id": "doc-001",
        "document_name": "lease_2024.pdf",
        "page_number": 1,
        "chunk_text": "John Smith (Landlord) and Jane Doe (Tenant) entered into a Lease Agreement.",
        "relevance_score": 0.92,
        "section": "PARTIES",
    },
    {
        "evidence_id": "EVD-002",
        "document_id": "doc-001",
        "document_name": "lease_2024.pdf",
        "page_number": 2,
        "chunk_text": "The lease term commences February 1, 2024 and terminates January 31, 2025.",
        "relevance_score": 0.88,
        "section": "TERM",
    },
    {
        "evidence_id": "EVD-003",
        "document_id": "doc-001",
        "document_name": "lease_2024.pdf",
        "page_number": 3,
        "chunk_text": "Monthly rent is $2,500.00 due on the first of each month. Case No. LC-2024-001.",
        "relevance_score": 0.85,
        "section": "RENT",
    },
]

MOCK_DRAFT_CONTENT = """INTERNAL CASE MEMO
==================
Case Reference: LC-2024-001
Date Prepared: May 15, 2024
Prepared By: AI Draft System — Pearson Specter Litt

1. PARTIES INVOLVED
   - John Smith (Landlord) [EVD-001]
   - Jane Doe (Tenant) [EVD-001]

2. FACTUAL BACKGROUND
   A Lease Agreement was entered on an undisclosed date [EVD-001].

3. KEY DATES & DEADLINES
   - Lease Start: February 1, 2024 [EVD-002]
   - Lease End: January 31, 2025 [EVD-002]

4. DOCUMENT INVENTORY
   - lease_2024.pdf (Lease Agreement)

5. KEY LEGAL ISSUES
   Insufficient evidence available.

6. PRELIMINARY OBSERVATIONS
   The rent is $2,500 per month [EVD-003].

7. RECOMMENDED NEXT STEPS
   Review all document evidence for completeness.

EVIDENCE APPENDIX
   [EVD-001]: lease_2024.pdf, Page 1 — Parties section
   [EVD-002]: lease_2024.pdf, Page 2 — Term section
   [EVD-003]: lease_2024.pdf, Page 3 — Rent section
"""


class TestDraftGeneratorValidation:
    """Tests for citation validation logic."""

    def setup_method(self):
        self.gen = DraftGenerator()

    def test_validate_citations_all_valid(self):
        content, valid = self.gen._validate_citations(MOCK_DRAFT_CONTENT, MOCK_EVIDENCE)
        assert all(
            c["citation_id"] in {"EVD-001", "EVD-002", "EVD-003"}
            for c in valid
        )
        assert "[INVALID]" not in content

    def test_validate_citations_invalid_marked(self):
        content_with_bad = MOCK_DRAFT_CONTENT + " [EVD-999]"
        content, valid = self.gen._validate_citations(content_with_bad, MOCK_EVIDENCE)
        assert "[EVD-999][INVALID]" in content

    def test_validate_citations_empty_evidence(self):
        """All citations should be invalid when evidence is empty."""
        content, valid = self.gen._validate_citations(MOCK_DRAFT_CONTENT, [])
        assert len(valid) == 0
        assert "[INVALID]" in content

    def test_validate_citations_no_citations_in_draft(self):
        """Draft with no citations should produce empty valid list."""
        content = "This is a memo with no citations whatsoever."
        result_content, valid = self.gen._validate_citations(content, MOCK_EVIDENCE)
        assert valid == []
        assert result_content == content

    def test_validate_citations_returns_tuple(self):
        content, valid = self.gen._validate_citations("No cites", MOCK_EVIDENCE)
        assert isinstance(content, str)
        assert isinstance(valid, list)

    def test_validate_deduplicates_citations(self):
        """Same citation used multiple times should appear once in valid list."""
        content = "Facts [EVD-001] and more facts [EVD-001]."
        _, valid = self.gen._validate_citations(content, MOCK_EVIDENCE)
        ids = [c["citation_id"] for c in valid]
        assert len(ids) == len(set(ids))


class TestDraftGeneratorGenerate:
    """Tests for the full generate() pipeline (LLM mocked)."""

    @pytest.mark.asyncio
    async def test_generate_returns_required_keys(self):
        gen = DraftGenerator()

        mock_response = MagicMock()
        mock_response.content = MOCK_DRAFT_CONTENT

        with patch("services.draft_generator.retrieve_evidence", new=AsyncMock(return_value=MOCK_EVIDENCE)):
            with patch.object(gen, "_get_llm") as mock_llm_getter:
                mock_llm = AsyncMock()
                mock_llm.ainvoke = AsyncMock(return_value=mock_response)
                mock_llm_getter.return_value = mock_llm

                result = await gen.generate(["doc-001"])

        assert "content" in result
        assert "evidence" in result
        assert "citations" in result
        assert "patterns_applied" in result
        assert "generation_time_ms" in result

    @pytest.mark.asyncio
    async def test_generate_applies_patterns(self):
        """Patterns should be injected into the prompt and returned in result."""
        gen = DraftGenerator()
        patterns = [
            {"id": "p-001", "instruction": "Always include deadlines", "status": "active"},
            {"id": "p-002", "instruction": "Never speculate", "status": "active"},
        ]

        mock_response = MagicMock()
        mock_response.content = MOCK_DRAFT_CONTENT

        with patch("services.draft_generator.retrieve_evidence", new=AsyncMock(return_value=MOCK_EVIDENCE)):
            with patch.object(gen, "_get_llm") as mock_llm_getter:
                mock_llm = AsyncMock()
                mock_llm.ainvoke = AsyncMock(return_value=mock_response)
                mock_llm_getter.return_value = mock_llm

                result = await gen.generate(["doc-001"], learned_patterns=patterns)

        assert set(result["patterns_applied"]) == {"p-001", "p-002"}

    @pytest.mark.asyncio
    async def test_generate_no_evidence_still_runs(self):
        """Should still run even with no evidence retrieved."""
        gen = DraftGenerator()

        mock_response = MagicMock()
        mock_response.content = "INTERNAL CASE MEMO\nInsufficient evidence available."

        with patch("services.draft_generator.retrieve_evidence", new=AsyncMock(return_value=[])):
            with patch.object(gen, "_get_llm") as mock_llm_getter:
                mock_llm = AsyncMock()
                mock_llm.ainvoke = AsyncMock(return_value=mock_response)
                mock_llm_getter.return_value = mock_llm

                result = await gen.generate(["doc-001"])

        assert result["content"] != ""

    @pytest.mark.asyncio
    async def test_generate_raises_on_llm_error(self):
        """LLM exception should be wrapped in DraftGenerationError."""
        gen = DraftGenerator()

        with patch("services.draft_generator.retrieve_evidence", new=AsyncMock(return_value=MOCK_EVIDENCE)):
            with patch.object(gen, "_get_llm") as mock_llm_getter:
                mock_llm = AsyncMock()
                mock_llm.ainvoke = AsyncMock(side_effect=RuntimeError("LLM API error"))
                mock_llm_getter.return_value = mock_llm

                with pytest.raises(DraftGenerationError):
                    await gen.generate(["doc-001"])

    @pytest.mark.asyncio
    async def test_generate_time_ms_positive(self):
        """generation_time_ms should be a positive number."""
        gen = DraftGenerator()

        mock_response = MagicMock()
        mock_response.content = MOCK_DRAFT_CONTENT

        with patch("services.draft_generator.retrieve_evidence", new=AsyncMock(return_value=MOCK_EVIDENCE)):
            with patch.object(gen, "_get_llm") as mock_llm_getter:
                mock_llm = AsyncMock()
                mock_llm.ainvoke = AsyncMock(return_value=mock_response)
                mock_llm_getter.return_value = mock_llm

                result = await gen.generate(["doc-001"])

        assert result["generation_time_ms"] >= 0

    @pytest.mark.asyncio
    async def test_inactive_patterns_excluded(self):
        """Patterns with status != 'active' should not be applied."""
        gen = DraftGenerator()
        patterns = [
            {"id": "p-001", "instruction": "Include deadlines", "status": "active"},
            {"id": "p-002", "instruction": "Old rule", "status": "deprecated"},
        ]

        mock_response = MagicMock()
        mock_response.content = MOCK_DRAFT_CONTENT

        with patch("services.draft_generator.retrieve_evidence", new=AsyncMock(return_value=MOCK_EVIDENCE)):
            with patch.object(gen, "_get_llm") as mock_llm_getter:
                mock_llm = AsyncMock()
                mock_llm.ainvoke = AsyncMock(return_value=mock_response)
                mock_llm_getter.return_value = mock_llm

                result = await gen.generate(["doc-001"], learned_patterns=patterns)

        assert "p-001" in result["patterns_applied"]
        assert "p-002" not in result["patterns_applied"]
