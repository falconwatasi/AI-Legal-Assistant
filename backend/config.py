import os
from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):

    app_name: str = "Legal Document Intelligence System"
    app_env: str = "development"
    debug: bool = True
    log_level: str = "INFO"

    google_api_key: str = ""

    upload_dir: str = "./data/uploads"
    chroma_db_path: str = "./data/chroma_db"
    database_url: str = "sqlite+aiosqlite:///./data/app.db"

    llm_model: str = "gemini-2.5-flash"
    llm_temperature: float = 0.2
    llm_max_tokens: int = 4096

    embedding_model: str = "models/gemini-embedding-001"

    chunk_size: int = 1000
    chunk_overlap: int = 200

    retrieval_top_k: int = 5
    retrieval_candidates: int = 20

    host: str = "0.0.0.0"
    port: int = 8000

    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    model_config = {
        "env_file": "../.env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }

    def ensure_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        for dir_path in [self.upload_dir, self.chroma_db_path]:
            Path(dir_path).mkdir(parents=True, exist_ok=True)

        db_path = self.database_url.replace("sqlite+aiosqlite:///", "").replace("sqlite:///", "")
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    @property
    def sqlite_path(self) -> str:
        """Extract SQLite file path from database URL."""
        return self.database_url.replace("sqlite+aiosqlite:///", "").replace("sqlite:///", "")


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings
