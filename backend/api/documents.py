import json
import os
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from config import get_settings
from models.schemas import DocumentUploadResponse, DocumentDetail, DocumentSummary, StructuredFields, DocumentChunk
from models.database import execute_query, execute_insert
from services.job_manager import create_job, update_job, run_job_async
from graphs.document_graph import run_document_processing
from core.logging import get_logger
from core.exceptions import DocumentNotFoundError

router = APIRouter()
logger = get_logger(__name__)

ALLOWED_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/tiff",
    "image/bmp",
    "application/octet-stream",
}
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp"}


async def _process_and_store(document_id: str, file_path: str, job_id: str):
    """Background task: run graph, update DB with results."""
    try:
        await update_job(job_id, "running", progress=0.1)
        final_state = await run_document_processing(document_id, file_path)

        structured = final_state.get("structured_fields", {})
        errors = final_state.get("errors", [])
        now = datetime.utcnow().isoformat()

        await execute_insert(
            """UPDATE documents SET
                status = ?, raw_text = ?, cleaned_text = ?,
                structured_fields = ?, page_count = ?, avg_confidence = ?,
                processing_errors = ?, updated_at = ?
               WHERE id = ?""",
            (
                "processed" if not errors else "processed_with_errors",
                final_state.get("raw_text", ""),
                final_state.get("cleaned_text", ""),
                json.dumps(structured),
                final_state.get("page_count", 0),
                final_state.get("avg_confidence", 0.0),
                json.dumps(errors),
                now,
                document_id,
            ),
        )

        chunks = final_state.get("chunks", [])
        if chunks:
            for chunk in chunks:
                await execute_insert(
                    """INSERT OR IGNORE INTO document_chunks
                       (id, document_id, chunk_index, content, page_number, section, token_count, metadata)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        chunk["id"],
                        document_id,
                        chunk["chunk_index"],
                        chunk["content"],
                        chunk.get("page_number"),
                        chunk.get("section", ""),
                        chunk.get("token_count", 0),
                        json.dumps(chunk.get("metadata", {})),
                    ),
                )

        await update_job(
            job_id, "completed", progress=1.0,
            result={"document_id": document_id, "chunks": len(chunks)}
        )
        logger.info("document_processing_complete", document_id=document_id, chunks=len(chunks))

    except Exception as e:
        logger.error("document_processing_background_failed", error=str(e))
        now = datetime.utcnow().isoformat()
        await execute_insert(
            "UPDATE documents SET status = 'failed', processing_errors = ?, updated_at = ? WHERE id = ?",
            (json.dumps([str(e)]), now, document_id),
        )
        await update_job(job_id, "failed", error=str(e))


@router.post("/documents/upload", response_model=DocumentUploadResponse, status_code=202)
async def upload_document(file: UploadFile = File(...)):
    """Upload a document and trigger background processing."""
    settings = get_settings()

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    document_id = str(uuid.uuid4())
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = upload_dir / f"{document_id}{ext}"

    contents = await file.read()
    file_size = len(contents)

    with open(file_path, "wb") as f:
        f.write(contents)

    now = datetime.utcnow().isoformat()
    await execute_insert(
        """INSERT INTO documents
           (id, filename, file_type, file_size, file_path, status, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (document_id, file.filename or "upload", ext.lstrip("."), file_size, str(file_path), "pending", now, now),
    )

    job_id = await create_job("document_processing", {"document_id": document_id})
    await run_job_async(job_id, _process_and_store, document_id, str(file_path), job_id)

    logger.info("document_uploaded", document_id=document_id, filename=file.filename, size=file_size)
    return DocumentUploadResponse(
        id=document_id,
        filename=file.filename or "upload",
        file_type=ext.lstrip("."),
        file_size=file_size,
        status="pending",
        job_id=job_id,
    )


@router.get("/documents", response_model=list[DocumentSummary])
async def list_documents():
    """List all documents with their processing status."""
    rows = await execute_query(
        "SELECT id, filename, file_type, file_size, status, page_count, avg_confidence, created_at FROM documents ORDER BY created_at DESC"
    )
    return [DocumentSummary(**dict(r)) for r in rows]


@router.get("/documents/{document_id}", response_model=DocumentDetail)
async def get_document(document_id: str):
    """Get full document detail including extracted content."""
    rows = await execute_query("SELECT * FROM documents WHERE id = ?", (document_id,))
    if not rows:
        raise DocumentNotFoundError(document_id)

    doc = dict(rows[0])

    structured_fields = None
    if doc.get("structured_fields"):
        try:
            sf = json.loads(doc["structured_fields"])
            structured_fields = StructuredFields(**sf)
        except Exception:
            structured_fields = StructuredFields()

    processing_errors = []
    if doc.get("processing_errors"):
        try:
            processing_errors = json.loads(doc["processing_errors"])
        except Exception:
            pass

    chunk_rows = await execute_query(
        "SELECT * FROM document_chunks WHERE document_id = ? ORDER BY chunk_index",
        (document_id,),
    )
    chunks = [
        DocumentChunk(
            id=r["id"],
            chunk_index=r["chunk_index"],
            content=r["content"],
            page_number=r.get("page_number"),
            section=r.get("section"),
            token_count=r.get("token_count"),
        )
        for r in chunk_rows
    ]

    return DocumentDetail(
        id=doc["id"],
        filename=doc["filename"],
        file_type=doc["file_type"],
        file_size=doc["file_size"],
        status=doc["status"],
        raw_text=doc.get("raw_text"),
        cleaned_text=doc.get("cleaned_text"),
        structured_fields=structured_fields,
        page_count=doc.get("page_count", 0),
        avg_confidence=doc.get("avg_confidence", 0.0),
        chunks=chunks,
        processing_errors=processing_errors,
        created_at=doc.get("created_at", ""),
        updated_at=doc.get("updated_at", ""),
    )


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(document_id: str):
    """Delete a document and all its chunks from DB and vector store."""
    rows = await execute_query("SELECT id, file_path FROM documents WHERE id = ?", (document_id,))
    if not rows:
        raise DocumentNotFoundError(document_id)

    doc = dict(rows[0])

    try:
        fp = Path(doc["file_path"])
        if fp.exists():
            fp.unlink()
    except Exception as e:
        logger.warning("file_delete_failed", path=doc["file_path"], error=str(e))

    from services.vector_store import delete_document_chunks
    await delete_document_chunks(document_id)

    await execute_insert("DELETE FROM documents WHERE id = ?", (document_id,))
    logger.info("document_deleted", document_id=document_id)
