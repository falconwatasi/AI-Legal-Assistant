from typing import Optional
from langgraph.graph import StateGraph, START, END

from graphs.state import DraftGenerationState
from graphs.nodes import (
    node_load_patterns,
    node_retrieve_evidence,
    node_validate_evidence,
    node_generate_draft,
    node_validate_citations,
    route_after_validate_evidence,
    route_after_validate_citations,
)
from core.logging import get_logger

logger = get_logger(__name__)


def build_draft_graph() -> StateGraph:
    """Build and compile the draft generation graph."""
    graph = StateGraph(DraftGenerationState)

    graph.add_node("load_patterns", node_load_patterns)
    graph.add_node("retrieve_evidence", node_retrieve_evidence)
    graph.add_node("validate_evidence", node_validate_evidence)
    graph.add_node("generate_draft", node_generate_draft)
    graph.add_node("validate_citations", node_validate_citations)

    graph.add_edge(START, "load_patterns")
    graph.add_edge("load_patterns", "retrieve_evidence")
    graph.add_edge("retrieve_evidence", "validate_evidence")

    graph.add_conditional_edges(
        "validate_evidence",
        route_after_validate_evidence,
        {
            "generate_draft": "generate_draft",
            "end": END,
        },
    )

    graph.add_edge("generate_draft", "validate_citations")

    graph.add_conditional_edges(
        "validate_citations",
        route_after_validate_citations,
        {
            "generate_draft": "generate_draft",
            "end": END,
        },
    )

    return graph.compile()


_draft_graph = None


def get_draft_graph():
    global _draft_graph
    if _draft_graph is None:
        _draft_graph = build_draft_graph()
        logger.info("draft_graph_built")
    return _draft_graph


async def run_draft_generation(
    document_ids: list[str],
    query: Optional[str] = None,
) -> dict:
    """Run the draft generation graph.

    Args:
        document_ids: List of document IDs to generate the memo from.
        query: Optional focus query for retrieval.

    Returns:
        Final state dict with draft content and evidence.
    """
    graph = get_draft_graph()

    initial_state: DraftGenerationState = {
        "document_ids": document_ids,
        "query": query or "",
        "retrieved_evidence": [],
        "learned_patterns": [],
        "draft_content": "",
        "citations": [],
        "generation_status": "starting",
        "errors": [],
        "generation_time_ms": 0.0,
        "patterns_applied": [],
        "retry_count": 0,
    }

    logger.info("draft_graph_starting", document_ids=document_ids)
    final_state = await graph.ainvoke(initial_state)
    logger.info(
        "draft_graph_completed",
        status=final_state.get("generation_status"),
        citations=len(final_state.get("citations", [])),
    )
    return final_state
