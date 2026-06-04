import aiosqlite
from pathlib import Path
from core.logging import get_logger

logger = get_logger(__name__)

DATABASE_PATH = "./data/app.db"


def get_db_path() -> str:
    """Get the database file path."""
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    return DATABASE_PATH


async def get_connection() -> aiosqlite.Connection:
    """Get a database connection."""
    conn = await aiosqlite.connect(get_db_path())
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA journal_mode=WAL")
    await conn.execute("PRAGMA foreign_keys=ON")
    return conn


async def init_database() -> None:
    """Initialize database schema with all required tables."""
    logger.info("database_init", path=get_db_path())

    async with aiosqlite.connect(get_db_path()) as db:
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA foreign_keys=ON")

        # Documents table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                file_path TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                raw_text TEXT,
                cleaned_text TEXT,
                structured_fields TEXT,
                page_count INTEGER DEFAULT 0,
                avg_confidence REAL DEFAULT 0.0,
                processing_errors TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS document_chunks (
                id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                page_number INTEGER,
                section TEXT,
                token_count INTEGER,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS drafts (
                id TEXT PRIMARY KEY,
                document_ids TEXT NOT NULL,
                draft_type TEXT NOT NULL DEFAULT 'case_memo',
                query TEXT,
                content TEXT NOT NULL,
                evidence TEXT,
                citations TEXT,
                patterns_applied TEXT,
                generation_time_ms REAL,
                status TEXT NOT NULL DEFAULT 'generated',
                version INTEGER DEFAULT 1,
                parent_draft_id TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS operator_edits (
                id TEXT PRIMARY KEY,
                draft_id TEXT NOT NULL,
                original_content TEXT NOT NULL,
                edited_content TEXT NOT NULL,
                diff_summary TEXT,
                edit_categories TEXT,
                extracted_patterns TEXT,
                edit_distance INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (draft_id) REFERENCES drafts(id) ON DELETE CASCADE
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS learned_patterns (
                id TEXT PRIMARY KEY,
                pattern_type TEXT NOT NULL,
                description TEXT NOT NULL,
                instruction TEXT NOT NULL,
                source_edit_id TEXT,
                confidence REAL DEFAULT 0.5,
                times_applied INTEGER DEFAULT 0,
                times_helpful INTEGER DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (source_edit_id) REFERENCES operator_edits(id) ON DELETE SET NULL
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS processing_jobs (
                id TEXT PRIMARY KEY,
                job_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                progress REAL DEFAULT 0.0,
                result TEXT,
                error TEXT,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_chunks_document ON document_chunks(document_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_drafts_status ON drafts(status)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_edits_draft ON operator_edits(draft_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_patterns_status ON learned_patterns(status)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_patterns_type ON learned_patterns(pattern_type)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON processing_jobs(status)")

        await db.commit()
        logger.info("database_init_complete")


async def execute_query(query: str, params: tuple = ()) -> list[dict]:
    """Execute a SELECT query and return results as dicts."""
    async with aiosqlite.connect(get_db_path()) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def execute_insert(query: str, params: tuple = ()) -> str | None:
    """Execute an INSERT/UPDATE query and return last row id."""
    async with aiosqlite.connect(get_db_path()) as db:
        await db.execute(query, params)
        await db.commit()
        return str(db.total_changes)


async def execute_many(query: str, params_list: list[tuple]) -> None:
    """Execute a batch of INSERT/UPDATE queries."""
    async with aiosqlite.connect(get_db_path()) as db:
        await db.executemany(query, params_list)
        await db.commit()
