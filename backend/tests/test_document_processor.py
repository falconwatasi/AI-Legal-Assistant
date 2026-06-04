import uuid
import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path

from services.document_processor import DocumentProcessor, process_document
from core.exceptions import DocumentProcessingError


SAMPLE_TEXT = """
LEASE AGREEMENT

This agreement is entered between John Smith (Landlord) and Jane Doe (Tenant).
Case No. LC-2024-001. Date: January 15, 2024.

Section 1. TERM: February 1, 2024 to January 31, 2025.
Section 2. RENT: $2,500/month due the 1st of each month.
Plaintiff: John Smith. Defendant: Jane Doe.
"""


class TestDocumentProcessorFields:
    """Tests for structured field extraction."""

    def setup_method(self):
        self.proc = DocumentProcessor()

    def test_classify_lease_document(self):
        result = self.proc._classify_document(SAMPLE_TEXT)
        assert result == "lease_agreement"

    def test_classify_court_document(self):
        text = "The plaintiff filed a motion. The defendant responded. Court verdict: guilty."
        result = self.proc._classify_document(text)
        assert result == "court_document"

    def test_classify_contract(self):
        text = "This contract is agreed to by the parties. Both parties agree to the terms."
        result = self.proc._classify_document(text)
        assert result in ("contract", "general_legal_document")

    def test_classify_unknown(self):
        result = self.proc._classify_document("Some random text without legal keywords.")
        assert result == "general_legal_document"

    def test_extract_parties_landlord_tenant(self):
        parties = self.proc._extract_parties(SAMPLE_TEXT)
        assert len(parties) >= 1

    def test_extract_parties_deduplication(self):
        """Duplicate party names should not appear twice."""
        text = "Landlord: John Smith. Landlord: John Smith. Tenant: Jane Doe."
        parties = self.proc._extract_parties(text)
        names_lower = [p.lower() for p in parties]
        assert len(names_lower) == len(set(names_lower))

    def test_extract_dates_full(self):
        dates = self.proc._extract_dates(SAMPLE_TEXT)
        date_values = [d["date"] for d in dates]
        assert any("2024" in d for d in date_values)

    def test_extract_dates_iso_format(self):
        text = "The agreement starts on 2024-02-01 and ends on 2025-01-31."
        dates = self.proc._extract_dates(text)
        assert len(dates) >= 2

    def test_extract_case_numbers(self):
        case_numbers = self.proc._extract_case_numbers(SAMPLE_TEXT)
        assert "LC-2024-001" in case_numbers

    def test_extract_key_clauses(self):
        clauses = self.proc._extract_key_clauses(SAMPLE_TEXT)
        assert len(clauses) >= 1
        assert all("title" in c and "preview" in c for c in clauses)

    def test_extract_structured_fields_keys(self):
        fields = self.proc._extract_structured_fields(SAMPLE_TEXT)
        assert "document_type" in fields
        assert "parties" in fields
        assert "dates" in fields
        assert "case_numbers" in fields
        assert "key_clauses" in fields
        assert "summary" in fields

    def test_summary_truncated(self):
        """Summary should be truncated at 500 chars."""
        long_text = "A" * 1000
        fields = self.proc._extract_structured_fields(long_text)
        assert len(fields["summary"]) <= 504  # 500 + "..."

    def test_clean_text_normalizes_whitespace(self):
        dirty = "Hello\r\nWorld\r\n\r\n\r\n\r\nEnd"
        clean = self.proc._clean_text(dirty)
        assert "\n\n\n\n" not in clean

    def test_clean_text_removes_non_printable(self):
        dirty = "Hello\x00World\x01Test"
        clean = self.proc._clean_text(dirty)
        assert "\x00" not in clean
        assert "\x01" not in clean

    def test_clean_text_normalizes_quotes(self):
        dirty = "\u201cHello\u201d and \u2018World\u2019"
        clean = self.proc._clean_text(dirty)
        assert '"Hello"' in clean
        assert "'World'" in clean

    def test_clean_text_empty_input(self):
        assert self.proc._clean_text("") == ""
        assert self.proc._clean_text(None) == ""

    def test_parties_limited_to_ten(self):
        """Should not return more than 10 parties."""
        many = " ".join([f"Landlord: Person{i}." for i in range(20)])
        parties = self.proc._extract_parties(many)
        assert len(parties) <= 10


class TestDocumentProcessorUnsupportedType:
    """Tests for unsupported file types."""

    @pytest.mark.asyncio
    async def test_raises_on_unsupported_ext(self, tmp_path):
        proc = DocumentProcessor()
        f = tmp_path / "test.docx"
        f.write_text("hello")
        with pytest.raises(DocumentProcessingError):
            await proc.process_document(str(f), "doc-001")

    @pytest.mark.asyncio
    async def test_raises_on_missing_file(self, tmp_path):
        proc = DocumentProcessor()
        with pytest.raises(DocumentProcessingError):
            await proc.process_document(str(tmp_path / "nonexistent.pdf"), "doc-001")


class TestDocumentProcessorOutput:
    """Tests for the output structure."""

    @pytest.mark.asyncio
    async def test_process_returns_all_keys(self, tmp_path):
        """process_document should return a dict with all required keys."""
        proc = DocumentProcessor()

        with patch.object(proc, "_process_pdf") as mock_pdf:
            mock_pdf.return_value = {
                "raw_text": SAMPLE_TEXT,
                "page_count": 2,
                "confidence_scores": [0.95, 0.90],
            }
            f = tmp_path / "test.pdf"
            f.write_bytes(b"%PDF-1.4 fake")

            result = await proc.process_document(str(f), "doc-001")

        assert "raw_text" in result
        assert "cleaned_text" in result
        assert "structured_fields" in result
        assert "page_count" in result
        assert "avg_confidence" in result
        assert "errors" in result

    @pytest.mark.asyncio
    async def test_avg_confidence_calculated(self, tmp_path):
        """avg_confidence should be the mean of confidence_scores."""
        proc = DocumentProcessor()

        with patch.object(proc, "_process_pdf") as mock_pdf:
            mock_pdf.return_value = {
                "raw_text": SAMPLE_TEXT,
                "page_count": 2,
                "confidence_scores": [0.8, 0.6],
            }
            f = tmp_path / "test.pdf"
            f.write_bytes(b"%PDF-1.4 fake")
            result = await proc.process_document(str(f), "doc-002")

        assert abs(result["avg_confidence"] - 0.70) < 0.01

    @pytest.mark.asyncio
    async def test_no_confidence_scores_gives_zero(self, tmp_path):
        """Empty confidence_scores should result in avg_confidence = 0.0."""
        proc = DocumentProcessor()
        with patch.object(proc, "_process_pdf") as mock_pdf:
            mock_pdf.return_value = {
                "raw_text": SAMPLE_TEXT,
                "page_count": 1,
                "confidence_scores": [],
            }
            f = tmp_path / "test.pdf"
            f.write_bytes(b"%PDF-1.4 fake")
            result = await proc.process_document(str(f), "doc-003")

        assert result["avg_confidence"] == 0.0
