from langgraph.graph import StateGraph, START, END

from graphs.state import DocumentProcessingState
from graphs.nodes import (
    node_detect_file_type,
    node_extract_text,
    node_chunk_and_index,
    node_finalize_processing,
)
from core.logging import get_logger

logger = get_logger(__name__)


def build_document_graph() -> StateGraph:
    """Build and compile the document processing graph."""
    graph = StateGraph(DocumentProcessingState)

    graph.add_node("detect_file_type", node_detect_file_type)
    graph.add_node("extract_text", node_extract_text)
    graph.add_node("chunk_and_index", node_chunk_and_index)
    graph.add_node("finalize", node_finalize_processing)

    graph.add_edge(START, "detect_file_type")
    graph.add_edge("detect_file_type", "extract_text")
    graph.add_edge("extract_text", "chunk_and_index")
    graph.add_edge("chunk_and_index", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile()



_document_graph = None


def get_document_graph():
    global _document_graph
    if _document_graph is None:
        _document_graph = build_document_graph()
        logger.info("document_graph_built")
    return _document_graph


async def run_document_processing(
    document_id: str,
    file_path: str,
) -> dict:
    """Run the document processing graph.

    Args:
        document_id: Database ID of the document.
        file_path: Path to the uploaded file.

    Returns:
        Final state dict with extracted content.
    """
    graph = get_document_graph()

    initial_state: DocumentProcessingState = {
        "document_id": document_id,
        "file_path": file_path,
        "file_type": "",
        "raw_text": "",
        "cleaned_text": "",
        "structured_fields": {},
        "chunks": [],
        "processing_status": "starting",
        "errors": [],
        "confidence_scores": {},
        "page_count": 0,
        "avg_confidence": 0.0,
    }

    logger.info("document_graph_starting", document_id=document_id)
    final_state = await graph.ainvoke(initial_state)
    logger.info(
        "document_graph_completed",
        document_id=document_id,
        status=final_state.get("processing_status"),
        chunks=len(final_state.get("chunks", [])),
    )
    return final_state
