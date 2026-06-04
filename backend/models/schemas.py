from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel, Field



class DocumentUploadResponse(BaseModel):
    """Response after uploading a document."""
    id: str
    filename: str
    file_type: str
    file_size: int
    status: str
    job_id: str
    message: str = "Document uploaded and processing started"


class StructuredFields(BaseModel):
    """Structured data extracted from a document."""
    document_type: str = ""
    parties: list[str] = Field(default_factory=list)
    dates: list[dict] = Field(default_factory=list)
    case_numbers: list[str] = Field(default_factory=list)
    key_clauses: list[dict] = Field(default_factory=list)
    summary: str = ""


class DocumentChunk(BaseModel):
    """A chunk of document text."""
    id: str
    chunk_index: int
    content: str
    page_number: int | None = None
    section: str | None = None
    token_count: int | None = None


class DocumentDetail(BaseModel):
    """Detailed view of a processed document."""
    id: str
    filename: str
    file_type: str
    file_size: int
    status: str
    raw_text: str | None = None
    cleaned_text: str | None = None
    structured_fields: StructuredFields | None = None
    page_count: int = 0
    avg_confidence: float = 0.0
    chunks: list[DocumentChunk] = Field(default_factory=list)
    processing_errors: list[str] = Field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""


class DocumentSummary(BaseModel):
    """Summary view for document listing."""
    id: str
    filename: str
    file_type: str
    file_size: int
    status: str
    page_count: int = 0
    avg_confidence: float = 0.0
    created_at: str = ""



class DraftRequest(BaseModel):
    """Request to generate a draft."""
    document_ids: list[str]
    query: str | None = None
    draft_type: str = "case_memo"


class EvidenceItem(BaseModel):
    """A piece of evidence supporting the draft."""
    evidence_id: str
    document_id: str
    document_name: str
    page_number: int | None = None
    chunk_text: str
    relevance_score: float
    section: str | None = None


class DraftResponse(BaseModel):
    """Response containing a generated draft."""
    id: str
    document_ids: list[str]
    draft_type: str
    content: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    citations: list[dict] = Field(default_factory=list)
    patterns_applied: list[str] = Field(default_factory=list)
    generation_time_ms: float = 0.0
    status: str = "generated"
    version: int = 1
    created_at: str = ""


class DraftSummary(BaseModel):
    """Summary view for draft listing."""
    id: str
    document_ids: list[str]
    draft_type: str
    status: str
    version: int = 1
    generation_time_ms: float = 0.0
    created_at: str = ""



class EditSubmission(BaseModel):
    """Operator's edit submission."""
    draft_id: str
    edited_content: str


class EditCategory(BaseModel):
    """Categorization of an edit."""
    category: str
    description: str
    original_text: str = ""
    edited_text: str = ""


class PatternDetail(BaseModel):
    """A learned pattern from operator edits."""
    id: str
    pattern_type: str
    description: str
    instruction: str
    confidence: float = 0.5
    times_applied: int = 0
    times_helpful: int = 0
    status: str = "active"
    created_at: str = ""


class EditAnalysisResponse(BaseModel):
    """Response after analyzing an edit."""
    id: str
    draft_id: str
    edit_categories: list[EditCategory] = Field(default_factory=list)
    extracted_patterns: list[PatternDetail] = Field(default_factory=list)
    edit_distance: int = 0
    diff_summary: str = ""
    message: str = "Edit analyzed and patterns extracted"


class ImprovementMetrics(BaseModel):
    """Metrics showing system improvement over time."""
    total_edits: int = 0
    total_patterns: int = 0
    active_patterns: int = 0
    avg_edit_distance_initial: float = 0.0
    avg_edit_distance_recent: float = 0.0
    improvement_percentage: float = 0.0
    pattern_categories: dict[str, int] = Field(default_factory=dict)
    recent_patterns: list[PatternDetail] = Field(default_factory=list)



class JobStatusResponse(BaseModel):
    """Status of a background processing job."""
    id: str
    job_type: str
    status: str
    progress: float = 0.0
    result: dict | None = None
    error: str | None = None
    created_at: str = ""
    updated_at: str = ""



class HealthCheckResponse(BaseModel):
    """System health status."""
    status: str = "healthy"
    version: str = "1.0.0"
    database: str = "connected"
    vector_store: str = "connected"
    timestamp: str = ""
