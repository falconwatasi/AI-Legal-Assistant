import os
import sys
import asyncio
import tempfile
import shutil
from pathlib import Path
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

sys.path.insert(0, str(Path(__file__).parent.parent))


def pytest_configure(config):
    """Set asyncio mode."""
    pass


pytest_asyncio.mode = "auto"


@pytest.fixture(scope="session")
def event_loop_policy():
    return asyncio.DefaultEventLoopPolicy()



@pytest.fixture(scope="session")
def tmp_dir():
    """Session-scoped temp directory, cleaned up after all tests."""
    d = tempfile.mkdtemp(prefix="ldis_test_")
    yield Path(d)
    shutil.rmtree(d, ignore_errors=True)


@pytest.fixture(scope="session")
def tmp_upload_dir(tmp_dir):
    d = tmp_dir / "uploads"
    d.mkdir(exist_ok=True)
    return d


@pytest.fixture(scope="session")
def tmp_db_path(tmp_dir):
    return str(tmp_dir / "test.db")


@pytest.fixture(scope="session")
def tmp_chroma_path(tmp_dir):
    d = tmp_dir / "chroma"
    d.mkdir(exist_ok=True)
    return str(d)



@pytest.fixture(scope="session", autouse=True)
def patch_settings(tmp_db_path, tmp_upload_dir, tmp_chroma_path):
    """Override settings for tests — use temp paths and disable LLM calls."""
    os.environ.setdefault("OPENAI_API_KEY", "sk-test-key-not-real")
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{tmp_db_path}"
    os.environ["UPLOAD_DIR"] = str(tmp_upload_dir)
    os.environ["CHROMA_DB_PATH"] = tmp_chroma_path
    os.environ["APP_ENV"] = "test"
    os.environ["DEBUG"] = "true"
    os.environ["EMBEDDING_MODEL"] = "models/gemini-embedding-001"
    yield



@pytest_asyncio.fixture(scope="session")
async def initialized_db():
    """Initialize the test database once for the session."""
    from models.database import init_database
    await init_database()
    yield



@pytest_asyncio.fixture(scope="session")
async def client(initialized_db) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP test client for the FastAPI app."""
    from main import create_app
    app = create_app()

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c



@pytest.fixture(scope="session")
def sample_text():
    """A synthetic legal document text for testing."""
    return """
LEASE AGREEMENT

This Lease Agreement ("Agreement") is entered into on January 15, 2024,
between John Smith ("Landlord") and Jane Doe ("Tenant").

Case No. LC-2024-001

PARTIES INVOLVED:
- Landlord: John Smith, 123 Main Street, New York, NY 10001
- Tenant: Jane Doe, 456 Oak Avenue, Brooklyn, NY 11201

Section 1. TERM
The lease term shall commence on February 1, 2024, and shall terminate on
January 31, 2025, unless earlier terminated in accordance with this Agreement.

Section 2. RENT
Tenant agrees to pay monthly rent of $2,500.00 due on the first day of each month.
Late payments after the 5th day will incur a penalty of $100.00.

Section 3. SECURITY DEPOSIT
Tenant has deposited $5,000.00 as security deposit upon signing this Agreement.

Section 4. TERMINATION
Either party may terminate this Agreement with 30 days written notice.
Termination date: January 31, 2025.

SIGNATURES
Landlord: John Smith          Date: January 15, 2024
Tenant:   Jane Doe            Date: January 15, 2024
""".strip()


@pytest.fixture
def sample_pdf_path(tmp_upload_dir, sample_text):
    """Create a minimal text file (simulating a processed document)."""
    path = tmp_upload_dir / "test_lease.txt"
    path.write_text(sample_text, encoding="utf-8")
    return str(path)
