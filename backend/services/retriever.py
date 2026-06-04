from typing import Optional
from models.database import execute_query
from services.vector_store import search_similar
from core.logging import get_logger
from core.exceptions import RetrievalError
from config import get_settings

logger = get_logger(__name__)


class EvidenceRetriever:
    """Retrieves grounded evidence from the vector store."""

    def __init__(self):
        self.settings = get_settings()

    async def retrieve(
        self,
        query: str,
        document_ids: Optional[list[str]] = None,
        top_k: Optional[int] = None,
    ) -> list[dict]:
        """Retrieve the most relevant evidence for a query.

        Args:
            query: The query or topic to retrieve evidence for.
            document_ids: Optional filter to specific documents.
            top_k: Number of evidence items to return.

        Returns:
            List of evidence dicts, each with an assigned EVD-XXX ID.
        """
        top_k = top_k or self.settings.retrieval_top_k
        candidates = self.settings.retrieval_candidates

        raw_results = await search_similar(
            query=query,
            n_results=candidates,
            document_ids=document_ids,
        )

        if not raw_results:
            logger.warning("no_results_from_vector_store", query=query[:50])
            return []

        filtered = [r for r in raw_results if r["score"] > 0.3]
        if not filtered:
            filtered = raw_results

        top_results = sorted(filtered, key=lambda x: x["score"], reverse=True)[:top_k]

        evidence = await self._package_evidence(top_results)

        logger.info(
            "evidence_retrieved",
            query_len=len(query),
            candidates=len(raw_results),
            returned=len(evidence),
        )
        return evidence

    async def _package_evidence(self, results: list[dict]) -> list[dict]:
        """Enrich raw search results with document metadata."""
        evidence = []
        for idx, result in enumerate(results):
            meta = result.get("metadata", {})
            document_id = meta.get("document_id", "")

            # Fetch document info
            doc_name = await self._get_document_name(document_id)

            evidence_id = f"EVD-{idx + 1:03d}"
            evidence.append(
                {
                    "evidence_id": evidence_id,
                    "document_id": document_id,
                    "document_name": doc_name,
                    "page_number": meta.get("page_number"),
                    "chunk_text": result["content"],
                    "relevance_score": result["score"],
                    "section": meta.get("section", ""),
                    "chunk_id": result.get("chunk_id", ""),
                }
            )
        return evidence

    async def _get_document_name(self, document_id: str) -> str:
        """Fetch document filename from database."""
        if not document_id:
            return "Unknown Document"
        try:
            rows = await execute_query(
                "SELECT filename FROM documents WHERE id = ?", (document_id,)
            )
            if rows:
                return rows[0]["filename"]
        except Exception:
            pass
        return "Unknown Document"

    def format_evidence_context(self, evidence: list[dict]) -> str:
        """Format evidence into a context string for LLM injection."""
        if not evidence:
            return "No evidence available."

        lines = ["=== EVIDENCE ==="]
        for ev in evidence:
            lines.append(
                f"\n[{ev['evidence_id']}] Source: {ev['document_name']}"
                + (f", Page {ev['page_number']}" if ev.get("page_number") else "")
                + f", Score: {ev['relevance_score']:.2f}"
            )
            lines.append(f'"""{ev["chunk_text"]}"""')

        lines.append("\n=== END EVIDENCE ===")
        return "\n".join(lines)


_retriever = EvidenceRetriever()


async def retrieve_evidence(
    query: str,
    document_ids: Optional[list[str]] = None,
    top_k: Optional[int] = None,
) -> list[dict]:
    """Retrieve evidence for a query."""
    return await _retriever.retrieve(query, document_ids, top_k)


def format_evidence_context(evidence: list[dict]) -> str:
    """Format evidence for LLM context."""
    return _retriever.format_evidence_context(evidence)
