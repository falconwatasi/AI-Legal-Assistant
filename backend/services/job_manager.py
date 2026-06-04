import asyncio
import json
import uuid
from datetime import datetime
from typing import Callable, Any, Optional

from models.database import execute_query, execute_insert
from core.logging import get_logger
from core.exceptions import JobNotFoundError

logger = get_logger(__name__)

_running_tasks: dict[str, asyncio.Task] = {}


async def create_job(job_type: str, metadata: dict | None = None) -> str:
    """Create a new job record and return its ID."""
    job_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    await execute_insert(
        """INSERT INTO processing_jobs
           (id, job_type, status, progress, result, error, metadata, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            job_id,
            job_type,
            "pending",
            0.0,
            None,
            None,
            json.dumps(metadata or {}),
            now,
            now,
        ),
    )
    logger.info("job_created", job_id=job_id, job_type=job_type)
    return job_id


async def update_job(
    job_id: str,
    status: str,
    progress: float = 0.0,
    result: dict | None = None,
    error: str | None = None,
) -> None:
    """Update a job's status in the database."""
    now = datetime.utcnow().isoformat()
    await execute_insert(
        """UPDATE processing_jobs
           SET status = ?, progress = ?, result = ?, error = ?, updated_at = ?
           WHERE id = ?""",
        (
            status,
            progress,
            json.dumps(result) if result else None,
            error,
            now,
            job_id,
        ),
    )


async def get_job(job_id: str) -> dict:
    """Get job status by ID."""
    rows = await execute_query(
        "SELECT * FROM processing_jobs WHERE id = ?", (job_id,)
    )
    if not rows:
        raise JobNotFoundError(job_id)

    row = dict(rows[0])
    if row.get("result"):
        try:
            row["result"] = json.loads(row["result"])
        except Exception:
            pass
    if row.get("metadata"):
        try:
            row["metadata"] = json.loads(row["metadata"])
        except Exception:
            pass
    return row


async def run_job_async(
    job_id: str,
    coro_fn: Callable,
    *args: Any,
    **kwargs: Any,
) -> None:
    """Run a coroutine as a background job, updating status on completion."""

    async def _wrapper():
        try:
            await update_job(job_id, "running", progress=0.1)
            result = await coro_fn(*args, **kwargs)
            await update_job(job_id, "completed", progress=1.0, result=result or {})
            logger.info("job_completed", job_id=job_id)
        except Exception as e:
            logger.error("job_failed", job_id=job_id, error=str(e))
            await update_job(job_id, "failed", error=str(e))
        finally:
            _running_tasks.pop(job_id, None)

    task = asyncio.create_task(_wrapper())
    _running_tasks[job_id] = task


async def list_jobs(limit: int = 20) -> list[dict]:
    """List recent jobs."""
    rows = await execute_query(
        "SELECT * FROM processing_jobs ORDER BY created_at DESC LIMIT ?",
        (limit,),
    )
    result = []
    for row in rows:
        r = dict(row)
        if r.get("result"):
            try:
                r["result"] = json.loads(r["result"])
            except Exception:
                pass
        result.append(r)
    return result
