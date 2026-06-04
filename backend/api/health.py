from datetime import datetime
from fastapi import APIRouter
from models.schemas import HealthCheckResponse
from models.database import execute_query
from services.vector_store import get_collection_stats
from core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """Return system health and dependency status."""
    db_status = "connected"
    vs_status = "connected"

    try:
        await execute_query("SELECT 1")
    except Exception as e:
        db_status = f"error: {e}"

    try:
        stats = get_collection_stats()
        vs_status = f"connected ({stats['total_chunks']} chunks)"
    except Exception as e:
        vs_status = f"error: {e}"

    return HealthCheckResponse(
        status="healthy" if "error" not in db_status else "degraded",
        version="1.0.0",
        database=db_status,
        vector_store=vs_status,
        timestamp=datetime.utcnow().isoformat(),
    )
