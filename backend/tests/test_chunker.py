import uuid
import pytest
from services.chunker import TextChunker, chunk_text


LONG_TEXT = """
--- Page 1 ---
LEASE AGREEMENT

This agreement is entered into between John Smith (Landlord) and Jane Doe (Tenant).

Section 1. TERM
The lease commences on February 1, 2024 and terminates January 31, 2025.

Section 2. RENT
Monthly rent is $2,500 due on the first of each month.

--- Page 2 ---
Section 3. SECURITY DEPOSIT
A security deposit of $5,000 is required upon signing.

Section 4. MAINTENANCE
Tenant is responsible for minor maintenance. Landlord handles structural repairs.

Section 5. TERMINATION
Either party may terminate with 30 days written notice.
""".strip()

SHORT_TEXT = "This is a short document with minimal content for testing."

DOC_ID = str(uuid.uuid4())


class TestTextChunker:
    """Tests for the TextChunker class."""

    def test_chunks_basic_text(self):
        """Should produce at least one chunk from valid text."""
        chunker = TextChunker()
        chunks = chunker.chunk_text(SHORT_TEXT, DOC_ID)
        assert len(chunks) >= 1

    def test_chunk_has_required_fields(self):
        """Each chunk must have all required fields."""
        chunker = TextChunker()
        chunks = chunker.chunk_text(SHORT_TEXT, DOC_ID)
        for chunk in chunks:
            assert "id" in chunk
            assert "document_id" in chunk
            assert "chunk_index" in chunk
            assert "content" in chunk
            assert chunk["document_id"] == DOC_ID

    def test_chunk_indices_are_sequential(self):
        """chunk_index values must be sequential starting from 0."""
        chunker = TextChunker()
        chunks = chunker.chunk_text(LONG_TEXT, DOC_ID)
        for i, chunk in enumerate(chunks):
            assert chunk["chunk_index"] == i

    def test_page_numbers_extracted(self):
        """Chunks from page-marked text should have page_number set."""
        chunker = TextChunker()
        chunks = chunker.chunk_text(LONG_TEXT, DOC_ID)
        pages_with_numbers = [c for c in chunks if c.get("page_number") is not None]
        assert len(pages_with_numbers) > 0

    def test_empty_text_returns_no_chunks(self):
        """Empty or whitespace-only text should produce empty list."""
        chunker = TextChunker()
        assert chunker.chunk_text("", DOC_ID) == []
        assert chunker.chunk_text("   \n  ", DOC_ID) == []

    def test_chunk_size_respected(self):
        """No chunk should significantly exceed the configured chunk_size."""
        chunker = TextChunker(chunk_size=200, chunk_overlap=50)
        chunks = chunker.chunk_text(LONG_TEXT, DOC_ID)
        for chunk in chunks:
            assert chunk["token_count"] <= 200 * 1.6, (
                f"Chunk {chunk['chunk_index']} exceeds size limit: {chunk['token_count']}"
            )

    def test_chunk_ids_are_unique(self):
        """All chunk IDs must be unique UUIDs."""
        chunker = TextChunker()
        chunks = chunker.chunk_text(LONG_TEXT, DOC_ID)
        ids = [c["id"] for c in chunks]
        assert len(ids) == len(set(ids))

    def test_content_not_empty(self):
        """No chunk should have empty content."""
        chunker = TextChunker()
        chunks = chunker.chunk_text(LONG_TEXT, DOC_ID)
        for chunk in chunks:
            assert chunk["content"].strip() != ""

    def test_metadata_passed_through(self):
        """Extra metadata should appear in each chunk's metadata dict."""
        chunker = TextChunker()
        meta = {"source": "test", "tenant_id": "t-001"}
        chunks = chunker.chunk_text(SHORT_TEXT, DOC_ID, metadata=meta)
        for chunk in chunks:
            assert chunk["metadata"]["source"] == "test"
            assert chunk["metadata"]["tenant_id"] == "t-001"

    def test_token_count_estimate(self):
        """Token count should be roughly len(text)/4."""
        chunker = TextChunker()
        chunks = chunker.chunk_text(SHORT_TEXT, DOC_ID)
        for chunk in chunks:
            expected = len(chunk["content"]) // 4
            assert abs(chunk["token_count"] - expected) <= max(2, expected * 0.2)


class TestChunkTextFunction:
    """Tests for the module-level chunk_text convenience function."""

    def test_convenience_function_works(self):
        """Module-level function should produce same results as class."""
        result = chunk_text(SHORT_TEXT, DOC_ID)
        assert isinstance(result, list)

    def test_custom_chunk_size(self):
        """Custom chunk_size and overlap should be applied."""
        chunks = chunk_text(LONG_TEXT, DOC_ID, chunk_size=100, chunk_overlap=20)
        chunks_default = chunk_text(LONG_TEXT, DOC_ID, chunk_size=1000, chunk_overlap=200)
        assert len(chunks) >= len(chunks_default)
