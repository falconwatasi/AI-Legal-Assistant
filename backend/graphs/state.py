import operator
from typing import Annotated, TypedDict


class DocumentProcessingState(TypedDict):
    """State for the document processing workflow."""
    document_id: str
    file_path: str
    file_type: str
    raw_text: str
    cleaned_text: str
    structured_fields: dict
    chunks: list[dict]
    processing_status: str
    errors: Annotated[list[str], operator.add]
    confidence_scores: dict
    page_count: int
    avg_confidence: float


class DraftGenerationState(TypedDict):
    """State for the draft generation workflow."""
    document_ids: list[str]
    query: str
    retrieved_evidence: list[dict]
    learned_patterns: list[dict]
    draft_content: str
    citations: list[dict]
    generation_status: str
    errors: Annotated[list[str], operator.add]
    generation_time_ms: float
    patterns_applied: list[str]
    retry_count: int
