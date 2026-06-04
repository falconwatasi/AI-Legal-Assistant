import json
from pathlib import Path

from graphs.state import DocumentProcessingState, DraftGenerationState
from services.document_processor import process_document
from services.chunker import chunk_text
from services.vector_store import index_chunks
from services.retriever import retrieve_evidence, format_evidence_context
from services.draft_generator import generate_draft
from services.improvement_engine import get_active_patterns
from core.logging import get_logger

logger = get_logger(__name__)


async def node_detect_file_type(state: DocumentProcessingState) -> dict:
    """Detect file type from path."""
    ext = Path(state["file_path"]).suffix.lower()
    logger.info("node_detect_file_type", file_type=ext, document_id=state["document_id"])
    return {"file_type": ext, "processing_status": "detecting"}


async def node_extract_text(state: DocumentProcessingState) -> dict:
    """Extract raw text from the document."""
    logger.info("node_extract_text", document_id=state["document_id"])
    try:
        result = await process_document(state["file_path"], state["document_id"])
        return {
            "raw_text": result["raw_text"],
            "cleaned_text": result["cleaned_text"],
            "structured_fields": result["structured_fields"],
            "page_count": result["page_count"],
            "avg_confidence": result["avg_confidence"],
            "errors": result.get("errors", []),
            "processing_status": "extracted",
        }
    except Exception as e:
        logger.error("node_extract_text_failed", error=str(e))
        return {
            "raw_text": "",
            "cleaned_text": "",
            "structured_fields": {},
            "page_count": 0,
            "avg_confidence": 0.0,
            "errors": [str(e)],
            "processing_status": "extraction_failed",
        }


async def node_chunk_and_index(state: DocumentProcessingState) -> dict:
    """Chunk the cleaned text and index in ChromaDB."""
    logger.info("node_chunk_and_index", document_id=state["document_id"])
    if not state.get("cleaned_text"):
        return {"chunks": [], "processing_status": "no_text_to_chunk"}

    try:
        chunks = chunk_text(
            text=state["cleaned_text"],
            document_id=state["document_id"],
            metadata={"file_type": state.get("file_type", "")},
        )
        await index_chunks(chunks)
        return {
            "chunks": chunks,
            "processing_status": "indexed",
        }
    except Exception as e:
        logger.error("node_chunk_and_index_failed", error=str(e))
        return {
            "chunks": [],
            "errors": [f"Chunking/indexing error: {e}"],
            "processing_status": "indexing_failed",
        }


async def node_finalize_processing(state: DocumentProcessingState) -> dict:
    """Mark document processing as complete."""
    logger.info(
        "node_finalize_processing",
        document_id=state["document_id"],
        chunks=len(state.get("chunks", [])),
    )
    return {"processing_status": "completed"}



async def node_load_patterns(state: DraftGenerationState) -> dict:
    """Load active learned patterns from the improvement engine."""
    logger.info("node_load_patterns")
    try:
        patterns = await get_active_patterns(limit=15)
        return {"learned_patterns": patterns}
    except Exception as e:
        logger.warning("node_load_patterns_failed", error=str(e))
        return {"learned_patterns": []}


async def node_retrieve_evidence(state: DraftGenerationState) -> dict:
    """Retrieve relevant evidence chunks from the vector store."""
    logger.info("node_retrieve_evidence", document_ids=state["document_ids"])
    try:
        query = state.get("query") or "legal parties facts dates obligations issues"
        evidence = await retrieve_evidence(
            query=query,
            document_ids=state["document_ids"],
        )
        return {"retrieved_evidence": evidence}
    except Exception as e:
        logger.error("node_retrieve_evidence_failed", error=str(e))
        return {
            "retrieved_evidence": [],
            "errors": [f"Retrieval error: {e}"],
        }


async def node_validate_evidence(state: DraftGenerationState) -> dict:
    """Validate that sufficient evidence was retrieved."""
    evidence = state.get("retrieved_evidence", [])
    if not evidence:
        logger.warning("node_validate_evidence_no_evidence")
        return {
            "generation_status": "insufficient_evidence",
            "errors": ["No evidence found for the specified documents"],
        }
    logger.info("node_validate_evidence_ok", count=len(evidence))
    return {"generation_status": "evidence_ready"}


async def node_generate_draft(state: DraftGenerationState) -> dict:
    """Generate the draft using LLM with evidence and patterns."""
    logger.info("node_generate_draft")
    try:
        result = await generate_draft(
            document_ids=state["document_ids"],
            query=state.get("query"),
            learned_patterns=state.get("learned_patterns", []),
        )
        return {
            "draft_content": result["content"],
            "citations": result["citations"],
            "patterns_applied": result["patterns_applied"],
            "generation_time_ms": result["generation_time_ms"],
            "retrieved_evidence": result["evidence"],
            "generation_status": "generated",
        }
    except Exception as e:
        logger.error("node_generate_draft_failed", error=str(e))
        return {
            "draft_content": "",
            "citations": [],
            "errors": [f"Draft generation error: {e}"],
            "generation_status": "generation_failed",
        }


async def node_validate_citations(state: DraftGenerationState) -> dict:
    """Validate that citations in the draft are valid."""
    content = state.get("draft_content", "")
    if "[INVALID]" in content:
        retry = state.get("retry_count", 0)
        if retry < 1:
            logger.warning("node_validate_citations_invalid_found_retrying")
            return {"generation_status": "retry", "retry_count": retry + 1}
    logger.info("node_validate_citations_ok")
    return {"generation_status": "completed"}



def route_after_validate_evidence(state: DraftGenerationState) -> str:
    """Route: if insufficient evidence, go to end; otherwise generate."""
    if state.get("generation_status") == "insufficient_evidence":
        return "end"
    return "generate_draft"


def route_after_validate_citations(state: DraftGenerationState) -> str:
    """Route: if citations invalid and retry allowed, regenerate; else end."""
    if state.get("generation_status") == "retry" and state.get("retry_count", 0) <= 1:
        return "generate_draft"
    return "end"
