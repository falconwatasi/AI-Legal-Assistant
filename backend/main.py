import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from config import get_settings
from core.logging import setup_logging, get_logger
from core.middleware import RequestLoggingMiddleware, app_error_handler, generic_error_handler
from core.exceptions import AppError
from models.database import init_database
from api.router import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger = get_logger("main")

    settings = get_settings()
    settings.ensure_directories()

    logger.info("app_starting", env=settings.app_env)

    await init_database()
    logger.info("database_ready")

    try:
        from services.vector_store import _get_model
        _get_model()
        logger.info("embedding_model_ready")
    except Exception as e:
        logger.warning("embedding_model_warmup_failed", error=str(e))

    logger.info("app_ready", host=settings.host, port=settings.port)
    yield

    logger.info("app_shutting_down")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Legal Document Intelligence System",
        description="Pearson Specter Litt — Document Understanding, Grounded Drafting & Improvement from Edits",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(RequestLoggingMiddleware)

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(Exception, generic_error_handler)
    app.include_router(router)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    settings = get_settings()
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )
