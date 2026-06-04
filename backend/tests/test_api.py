import json
import uuid
from io import BytesIO
from pathlib import Path
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch, MagicMock



def make_pdf_bytes() -> bytes:
    """Return a minimal valid-looking PDF byte string."""
    return b"""%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj
3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R>>endobj
xref
0 4
0000000000 65535 f 
trailer<</Size 4/Root 1 0 R>>
startxref
0
%%EOF"""


def make_test_client():
    """Create a fresh async client for the app."""
    import sys, os
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from main import create_app
    app = create_app()
    return app



class TestHealthEndpoint:
    """Tests for GET /api/health."""

    @pytest.mark.asyncio
    async def test_health_returns_200(self, client):
        resp = await client.get("/api/health")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_health_response_schema(self, client):
        resp = await client.get("/api/health")
        data = resp.json()
        assert "status" in data
        assert "version" in data
        assert "database" in data
        assert "vector_store" in data
        assert "timestamp" in data

    @pytest.mark.asyncio
    async def test_health_status_healthy(self, client):
        resp = await client.get("/api/health")
        data = resp.json()
        assert data["status"] in ("healthy", "degraded")



class TestDocumentEndpoints:
    """Tests for /api/documents/* endpoints."""

    @pytest.mark.asyncio
    async def test_list_documents_empty(self, client):
        resp = await client.get("/api/documents")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_upload_document_success(self, client):
        """Upload a PDF and verify response schema."""
        with patch("api.documents.run_job_async", new=AsyncMock()):
            with patch("api.documents.run_document_processing", new=AsyncMock(return_value={
                "raw_text": "test", "cleaned_text": "test",
                "structured_fields": {}, "page_count": 1, "avg_confidence": 0.9,
                "chunks": [], "errors": [],
            })):
                resp = await client.post(
                    "/api/documents/upload",
                    files={"file": ("test.pdf", BytesIO(make_pdf_bytes()), "application/pdf")},
                )

        assert resp.status_code == 202
        data = resp.json()
        assert "id" in data
        assert "job_id" in data
        assert "status" in data
        assert data["filename"] == "test.pdf"

    @pytest.mark.asyncio
    async def test_upload_unsupported_type_rejected(self, client):
        resp = await client.post(
            "/api/documents/upload",
            files={"file": ("test.docx", BytesIO(b"fake"), "application/octet-stream")},
        )
        assert resp.status_code == 415

    @pytest.mark.asyncio
    async def test_get_nonexistent_document_404(self, client):
        resp = await client.get(f"/api/documents/{uuid.uuid4()}")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_nonexistent_document_404(self, client):
        resp = await client.delete(f"/api/documents/{uuid.uuid4()}")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_upload_and_retrieve_document(self, client):
        """Upload a document, then GET it and verify fields."""
        with patch("api.documents.run_job_async", new=AsyncMock()):
            upload_resp = await client.post(
                "/api/documents/upload",
                files={"file": ("contract.pdf", BytesIO(make_pdf_bytes()), "application/pdf")},
            )
        assert upload_resp.status_code == 202
        doc_id = upload_resp.json()["id"]

        get_resp = await client.get(f"/api/documents/{doc_id}")
        assert get_resp.status_code == 200
        data = get_resp.json()
        assert data["id"] == doc_id
        assert data["filename"] == "contract.pdf"

    @pytest.mark.asyncio
    async def test_upload_and_delete_document(self, client):
        """Upload then delete a document — should return 204."""
        with patch("api.documents.run_job_async", new=AsyncMock()):
            upload_resp = await client.post(
                "/api/documents/upload",
                files={"file": ("todelete.pdf", BytesIO(make_pdf_bytes()), "application/pdf")},
            )
        doc_id = upload_resp.json()["id"]

        with patch("api.documents.delete_document_chunks", new=AsyncMock()):
            del_resp = await client.delete(f"/api/documents/{doc_id}")
        assert del_resp.status_code == 204



class TestDraftEndpoints:
    """Tests for /api/drafts/* endpoints."""

    @pytest.mark.asyncio
    async def test_list_drafts_empty(self, client):
        resp = await client.get("/api/drafts")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_generate_draft_missing_doc_ids(self, client):
        resp = await client.post("/api/drafts/generate", json={"document_ids": []})
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_generate_draft_nonexistent_doc(self, client):
        resp = await client.post(
            "/api/drafts/generate",
            json={"document_ids": [str(uuid.uuid4())]},
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_get_nonexistent_draft_404(self, client):
        resp = await client.get(f"/api/drafts/{uuid.uuid4()}")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_generate_draft_full_flow(self, client):
        """Upload doc → generate draft → retrieve draft."""
        with patch("api.documents.run_job_async", new=AsyncMock()):
            up = await client.post(
                "/api/documents/upload",
                files={"file": ("draft_test.pdf", BytesIO(make_pdf_bytes()), "application/pdf")},
            )
        doc_id = up.json()["id"]

        from models.database import execute_insert
        from datetime import datetime
        await execute_insert(
            "UPDATE documents SET status='processed', cleaned_text=?, raw_text=?, page_count=1 WHERE id=?",
            ("Sample processed text for testing.", "Sample raw text.", doc_id),
        )

        mock_state = {
            "draft_content": "INTERNAL CASE MEMO\n==================\nTest content [EVD-001]",
            "retrieved_evidence": [{
                "evidence_id": "EVD-001",
                "document_id": doc_id,
                "document_name": "draft_test.pdf",
                "page_number": 1,
                "chunk_text": "Sample text",
                "relevance_score": 0.9,
                "section": "",
            }],
            "citations": [{"citation_id": "EVD-001", "document_name": "draft_test.pdf", "page_number": 1, "relevance_score": 0.9}],
            "patterns_applied": [],
            "generation_time_ms": 250.0,
            "generation_status": "completed",
            "errors": [],
        }

        with patch("api.drafts.run_draft_generation", new=AsyncMock(return_value=mock_state)):
            draft_resp = await client.post(
                "/api/drafts/generate",
                json={"document_ids": [doc_id], "query": "lease terms"},
            )

        assert draft_resp.status_code == 201
        draft_data = draft_resp.json()
        assert "id" in draft_data
        assert "content" in draft_data
        draft_id = draft_data["id"]

        get_resp = await client.get(f"/api/drafts/{draft_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["id"] == draft_id



class TestEditEndpoints:
    """Tests for /api/edits/* endpoints."""

    @pytest.mark.asyncio
    async def test_list_patterns_empty(self, client):
        resp = await client.get("/api/edits/patterns")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_metrics_endpoint(self, client):
        resp = await client.get("/api/edits/metrics")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_edits" in data
        assert "active_patterns" in data
        assert "improvement_percentage" in data

    @pytest.mark.asyncio
    async def test_submit_edit_nonexistent_draft(self, client):
        resp = await client.post(
            "/api/edits/submit",
            json={"draft_id": str(uuid.uuid4()), "edited_content": "New content"},
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_submit_edit_no_changes_rejected(self, client):
        """Submitting unchanged content should return 400."""
        # First create a draft record
        from models.database import execute_insert
        from datetime import datetime
        draft_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        await execute_insert(
            """INSERT INTO drafts (id, document_ids, draft_type, content, status, version, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (draft_id, json.dumps(["doc-x"]), "case_memo", "Original content", "generated", 1, now, now),
        )

        resp = await client.post(
            "/api/edits/submit",
            json={"draft_id": draft_id, "edited_content": "Original content"},
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_delete_nonexistent_pattern(self, client):
        resp = await client.delete(f"/api/edits/patterns/{uuid.uuid4()}")
        assert resp.status_code in (204, 404)



class TestJobEndpoints:
    """Tests for /api/jobs/* endpoints."""

    @pytest.mark.asyncio
    async def test_list_jobs(self, client):
        resp = await client.get("/api/jobs")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_get_nonexistent_job(self, client):
        resp = await client.get(f"/api/jobs/{uuid.uuid4()}")
        assert resp.status_code == 404
