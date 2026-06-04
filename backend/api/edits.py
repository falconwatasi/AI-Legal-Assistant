import json
import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException

from models.schemas import EditSubmission, EditAnalysisResponse, EditCategory, PatternDetail, ImprovementMetrics
from models.database import execute_query, execute_insert
from services.edit_analyzer import analyze_edit
from services.improvement_engine import store_patterns, get_all_patterns, get_improvement_metrics, deprecate_pattern
from core.logging import get_logger
from core.exceptions import DraftNotFoundError

router = APIRouter()
logger = get_logger(__name__)


@router.post("/edits/submit", response_model=EditAnalysisResponse, status_code=201)
async def submit_edit(submission: EditSubmission):
    """Submit an operator edit for analysis and pattern extraction."""

    rows = await execute_query("SELECT * FROM drafts WHERE id = ?", (submission.draft_id,))
    if not rows:
        raise DraftNotFoundError(submission.draft_id)

    draft = dict(rows[0])
    original_content = draft.get("content", "")

    if original_content == submission.edited_content:
        raise HTTPException(status_code=400, detail="No changes detected between original and edited content")

    try:
        analysis = await analyze_edit(original_content, submission.edited_content)
    except Exception as e:
        logger.error("edit_analysis_failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Edit analysis failed: {e}")

    edit_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    await execute_insert(
        """INSERT INTO operator_edits
           (id, draft_id, original_content, edited_content, diff_summary,
            edit_categories, extracted_patterns, edit_distance, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            edit_id,
            submission.draft_id,
            original_content,
            submission.edited_content,
            analysis.get("diff_summary", ""),
            json.dumps(analysis.get("edit_categories", [])),
            json.dumps(analysis.get("extracted_patterns", [])),
            analysis.get("edit_distance", 0),
            now,
        ),
    )

    await execute_insert(
        "UPDATE drafts SET content = ?, updated_at = ? WHERE id = ?",
        (submission.edited_content, now, submission.draft_id),
    )

    raw_patterns = analysis.get("extracted_patterns", [])
    stored_patterns = []
    if raw_patterns:
        stored_patterns = await store_patterns(raw_patterns, edit_id)

    await execute_insert(
        "UPDATE drafts SET status = 'reviewed', updated_at = ? WHERE id = ?",
        (now, submission.draft_id),
    )

    logger.info(
        "edit_submitted",
        edit_id=edit_id,
        draft_id=submission.draft_id,
        patterns_extracted=len(stored_patterns),
        edit_distance=analysis.get("edit_distance", 0),
    )

    edit_categories = [
        EditCategory(**c) for c in analysis.get("edit_categories", [])
    ]
    pattern_details = [
        PatternDetail(
            id=p.get("id", str(uuid.uuid4())),
            pattern_type=p.get("pattern_type", "general"),
            description=p.get("description", ""),
            instruction=p.get("instruction", ""),
            confidence=p.get("confidence", 0.5),
            times_applied=0,
            times_helpful=0,
            status="active",
            created_at=now,
        )
        for p in stored_patterns
    ]

    return EditAnalysisResponse(
        id=edit_id,
        draft_id=submission.draft_id,
        edit_categories=edit_categories,
        extracted_patterns=pattern_details,
        edit_distance=analysis.get("edit_distance", 0),
        diff_summary=analysis.get("diff_summary", ""),
    )


@router.get("/edits/patterns", response_model=list[PatternDetail])
async def list_patterns():
    """List all learned patterns."""
    patterns = await get_all_patterns()
    result = []
    for p in patterns:
        try:
            result.append(PatternDetail(
                id=p["id"],
                pattern_type=p.get("pattern_type", "general"),
                description=p.get("description", ""),
                instruction=p.get("instruction", ""),
                confidence=p.get("confidence", 0.5),
                times_applied=p.get("times_applied", 0),
                times_helpful=p.get("times_helpful", 0),
                status=p.get("status", "active"),
                created_at=p.get("created_at", ""),
            ))
        except Exception:
            pass
    return result


@router.delete("/edits/patterns/{pattern_id}", status_code=204)
async def delete_pattern(pattern_id: str):
    """Deprecate a learned pattern."""
    success = await deprecate_pattern(pattern_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Pattern not found: {pattern_id}")


@router.get("/edits/metrics", response_model=ImprovementMetrics)
async def improvement_metrics():
    """Get improvement metrics for the dashboard."""
    metrics = await get_improvement_metrics()

    recent_patterns = []
    for p in metrics.get("recent_patterns", []):
        try:
            recent_patterns.append(PatternDetail(
                id=p["id"],
                pattern_type=p.get("pattern_type", "general"),
                description=p.get("description", ""),
                instruction=p.get("instruction", ""),
                confidence=p.get("confidence", 0.5),
                times_applied=p.get("times_applied", 0),
                times_helpful=p.get("times_helpful", 0),
                status=p.get("status", "active"),
                created_at=p.get("created_at", ""),
            ))
        except Exception:
            pass

    return ImprovementMetrics(
        total_edits=metrics.get("total_edits", 0),
        total_patterns=metrics.get("total_patterns", 0),
        active_patterns=metrics.get("active_patterns", 0),
        avg_edit_distance_initial=metrics.get("avg_edit_distance_initial", 0.0),
        avg_edit_distance_recent=metrics.get("avg_edit_distance_recent", 0.0),
        improvement_percentage=metrics.get("improvement_percentage", 0.0),
        pattern_categories=metrics.get("pattern_categories", {}),
        recent_patterns=recent_patterns,
    )
