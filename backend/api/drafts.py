import json
import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException

from models.schemas import DraftRequest, DraftResponse, DraftSummary, EvidenceItem
from models.database import execute_query, execute_insert
from graphs.draft_graph import run_draft_generation
from core.logging import get_logger
from core.exceptions import DraftNotFoundError

router = APIRouter()
logger = get_logger(__name__)


@router.post("/drafts/generate", response_model=DraftResponse, status_code=201)
async def generate_draft(request: DraftRequest):
    """Generate an Internal Case Memo from one or more documents."""
    if not request.document_ids:
        raise HTTPException(status_code=400, detail="At least one document_id is required")

    for doc_id in request.document_ids:
        rows = await execute_query("SELECT status FROM documents WHERE id = ?", (doc_id,))
        if not rows:
            raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")
        if rows[0]["status"] == "pending":
            raise HTTPException(status_code=409, detail=f"Document {doc_id} is still processing")

    try:
        final_state = await run_draft_generation(
            document_ids=request.document_ids,
            query=request.query,
        )
    except Exception as e:
        logger.error("draft_generation_failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Draft generation failed: {e}")

    if not final_state.get("draft_content"):
        errors = final_state.get("errors", [])
        raise HTTPException(
            status_code=500,
            detail=f"Draft generation produced no content. Errors: {errors}",
        )

    draft_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    evidence = final_state.get("retrieved_evidence", [])
    citations = final_state.get("citations", [])
    patterns_applied = final_state.get("patterns_applied", [])

    await execute_insert(
        """INSERT INTO drafts
           (id, document_ids, draft_type, query, content, evidence, citations,
            patterns_applied, generation_time_ms, status, version, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            draft_id,
            json.dumps(request.document_ids),
            request.draft_type,
            request.query,
            final_state["draft_content"],
            json.dumps(evidence),
            json.dumps(citations),
            json.dumps(patterns_applied),
            final_state.get("generation_time_ms", 0.0),
            "generated",
            1,
            now,
            now,
        ),
    )

    if patterns_applied:
        from services.improvement_engine import record_pattern_used
        await record_pattern_used(patterns_applied)

    logger.info("draft_created", draft_id=draft_id, document_ids=request.document_ids)

    evidence_items = [EvidenceItem(**ev) for ev in evidence]

    return DraftResponse(
        id=draft_id,
        document_ids=request.document_ids,
        draft_type=request.draft_type,
        content=final_state["draft_content"],
        evidence=evidence_items,
        citations=citations,
        patterns_applied=patterns_applied,
        generation_time_ms=final_state.get("generation_time_ms", 0.0),
        status="generated",
        version=1,
        created_at=now,
    )


@router.get("/drafts", response_model=list[DraftSummary])
async def list_drafts():
    """List all generated drafts."""
    rows = await execute_query(
        "SELECT id, document_ids, draft_type, status, version, generation_time_ms, created_at FROM drafts ORDER BY created_at DESC"
    )
    result = []
    for r in rows:
        d = dict(r)
        try:
            d["document_ids"] = json.loads(d.get("document_ids") or "[]")
        except Exception:
            d["document_ids"] = []
        result.append(DraftSummary(**d))
    return result


@router.get("/drafts/{draft_id}", response_model=DraftResponse)
async def get_draft(draft_id: str):
    """Get a specific draft with full evidence."""
    rows = await execute_query("SELECT * FROM drafts WHERE id = ?", (draft_id,))
    if not rows:
        raise DraftNotFoundError(draft_id)

    d = dict(rows[0])

    def parse_json(val, default):
        if not val:
            return default
        try:
            return json.loads(val)
        except Exception:
            return default

    document_ids = parse_json(d.get("document_ids"), [])
    evidence_raw = parse_json(d.get("evidence"), [])
    citations = parse_json(d.get("citations"), [])
    patterns_applied = parse_json(d.get("patterns_applied"), [])

    evidence_items = []
    for ev in evidence_raw:
        try:
            evidence_items.append(EvidenceItem(**ev))
        except Exception:
            pass

    return DraftResponse(
        id=d["id"],
        document_ids=document_ids,
        draft_type=d.get("draft_type", "case_memo"),
        content=d.get("content", ""),
        evidence=evidence_items,
        citations=citations,
        patterns_applied=patterns_applied,
        generation_time_ms=d.get("generation_time_ms", 0.0),
        status=d.get("status", "generated"),
        version=d.get("version", 1),
        created_at=d.get("created_at", ""),
    )
