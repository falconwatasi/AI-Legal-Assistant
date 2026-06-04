import re
import uuid
from core.logging import get_logger

logger = get_logger(__name__)


class TextChunker:
    """Chunks text with legal-document-aware splitting."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.section_patterns = [
            r"\n(?=(?:Section|Article|Clause|SECTION|ARTICLE|CLAUSE)\s+\d+)",
            r"\n(?=\d+\.\s+[A-Z])",
            r"\n(?=---\s*Page\s+\d+\s*---)",
            r"\n(?=[A-Z][A-Z\s]{5,}(?:\n|:))",  # ALL CAPS headers
        ]

    def chunk_text(
        self, text: str, document_id: str, metadata: dict | None = None
    ) -> list[dict]:
        """Split text into chunks with metadata.

        Args:
            text: The full document text
            document_id: ID of the source document
            metadata: Additional metadata to attach to each chunk

        Returns:
            List of chunk dicts with id, content, page_number, section, etc.
        """
        if not text or not text.strip():
            logger.warning("empty_text_for_chunking", document_id=document_id)
            return []

        metadata = metadata or {}

        sections = self._split_by_sections(text)

        chunks = []
        for section in sections:
            section_chunks = self._split_section(section["text"])
            for i, chunk_text in enumerate(section_chunks):
                chunk = {
                    "id": str(uuid.uuid4()),
                    "document_id": document_id,
                    "chunk_index": len(chunks),
                    "content": chunk_text.strip(),
                    "page_number": section.get("page_number"),
                    "section": section.get("section_title", ""),
                    "token_count": self._estimate_tokens(chunk_text),
                    "metadata": {
                        **metadata,
                        "section_index": i,
                        "total_section_chunks": len(section_chunks),
                    },
                }
                if chunk["content"]:
                    chunks.append(chunk)

        logger.info(
            "text_chunked",
            document_id=document_id,
            total_chunks=len(chunks),
            avg_chunk_size=sum(c["token_count"] for c in chunks) // max(len(chunks), 1),
        )
        return chunks

    def _split_by_sections(self, text: str) -> list[dict]:
        """Split text into sections based on legal document structure."""
        
        page_pattern = r"---\s*Page\s+(\d+)\s*---"
        pages = list(re.finditer(page_pattern, text))

        if not pages:
            return [{"text": text, "page_number": 1, "section_title": ""}]

        sections = []
        for i, page_match in enumerate(pages):
            start = page_match.end()
            end = pages[i + 1].start() if i + 1 < len(pages) else len(text)
            page_num = int(page_match.group(1))
            page_text = text[start:end].strip()

            if page_text:
                first_line = page_text.split("\n")[0].strip()
                section_title = first_line if len(first_line) < 100 else ""

                sections.append({
                    "text": page_text,
                    "page_number": page_num,
                    "section_title": section_title,
                })

        if not sections:
            sections = [{"text": text, "page_number": 1, "section_title": ""}]

        return sections

    def _split_section(self, text: str) -> list[str]:
        """Split a section into overlapping chunks."""
        if self._estimate_tokens(text) <= self.chunk_size:
            return [text] if text.strip() else []

        chunks = []
        paragraphs = re.split(r"\n\s*\n", text)

        current_chunk = ""
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if (
                self._estimate_tokens(current_chunk + "\n\n" + para) > self.chunk_size
                and current_chunk
            ):
                chunks.append(current_chunk)
                overlap_text = self._get_overlap_text(current_chunk)
                current_chunk = overlap_text + "\n\n" + para
            else:
                current_chunk = (
                    current_chunk + "\n\n" + para if current_chunk else para
                )

        if current_chunk.strip():
            chunks.append(current_chunk)

        final_chunks = []
        for chunk in chunks:
            if self._estimate_tokens(chunk) > self.chunk_size * 1.5:
                final_chunks.extend(self._force_split(chunk))
            else:
                final_chunks.append(chunk)

        return final_chunks

    def _get_overlap_text(self, text: str) -> str:
        """Get the last N tokens worth of text for overlap."""
        words = text.split()
        overlap_words = words[-self.chunk_overlap:]
        return " ".join(overlap_words)

    def _force_split(self, text: str) -> list[str]:
        """Force-split text that's too large into chunks at sentence boundaries."""
        sentences = re.split(r"(?<=[.!?])\s+", text)
        chunks = []
        current = ""

        for sentence in sentences:
            if self._estimate_tokens(current + " " + sentence) > self.chunk_size and current:
                chunks.append(current)
                overlap = self._get_overlap_text(current)
                current = overlap + " " + sentence
            else:
                current = current + " " + sentence if current else sentence

        if current.strip():
            chunks.append(current)

        return chunks

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count (roughly 4 chars per token)."""
        return len(text) // 4


def chunk_text(
    text: str,
    document_id: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    metadata: dict | None = None,
) -> list[dict]:
    """Chunk text with the given parameters."""
    chunker = TextChunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return chunker.chunk_text(text, document_id, metadata)
