from fastapi import APIRouter
from api.health import router as health_router
from api.documents import router as documents_router
from api.drafts import router as drafts_router
from api.edits import router as edits_router
from services.job_manager import get_job, list_jobs
from models.schemas import JobStatusResponse

router = APIRouter(prefix="/api")

router.include_router(health_router, tags=["health"])
router.include_router(documents_router, tags=["documents"])
router.include_router(drafts_router, tags=["drafts"])
router.include_router(edits_router, tags=["edits"])


@router.get("/jobs/{job_id}", response_model=JobStatusResponse, tags=["jobs"])
async def get_job_status(job_id: str):
    """Get background job status."""
    job = await get_job(job_id)
    return JobStatusResponse(
        id=job["id"],
        job_type=job["job_type"],
        status=job["status"],
        progress=job.get("progress", 0.0),
        result=job.get("result"),
        error=job.get("error"),
        created_at=job.get("created_at", ""),
        updated_at=job.get("updated_at", ""),
    )


@router.get("/jobs", response_model=list[JobStatusResponse], tags=["jobs"])
async def list_all_jobs():
    """List recent background jobs."""
    jobs = await list_jobs(limit=20)
    return [
        JobStatusResponse(
            id=j["id"],
            job_type=j["job_type"],
            status=j["status"],
            progress=j.get("progress", 0.0),
            result=j.get("result"),
            error=j.get("error"),
            created_at=j.get("created_at", ""),
            updated_at=j.get("updated_at", ""),
        )
        for j in jobs
    ]
