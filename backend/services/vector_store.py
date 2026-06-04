import json
from typing import Optional
import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from core.logging import get_logger
from core.exceptions import RetrievalError
from config import get_settings

logger = get_logger(__name__)

_client: Optional[chromadb.PersistentClient] = None
_embeddings: Optional[GoogleGenerativeAIEmbeddings] = None
COLLECTION_NAME = "legal_documents"


def _get_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        settings = get_settings()
        _client = chromadb.PersistentClient(
            path=settings.chroma_db_path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        logger.info("chroma_client_initialized", path=settings.chroma_db_path)
    return _client


def _get_embeddings() -> GoogleGenerativeAIEmbeddings:
    global _embeddings
    if _embeddings is None:
        settings = get_settings()
        if not settings.google_api_key:
            raise RetrievalError("Google API key not configured for embeddings")
        _embeddings = GoogleGenerativeAIEmbeddings(
            model=settings.embedding_model,
            google_api_key=settings.google_api_key,
        )
        logger.info("google_embeddings_initialized", model=settings.embedding_model)
    return _embeddings


def _get_model():
    """Compatibility wrapper for legacy calls (though we should migrate away)."""
    return _get_embeddings()


def _get_collection() -> chromadb.Collection:
    client = _get_client()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a list of texts using Google's embedding model."""
    embeddings_service = _get_embeddings()
    if len(texts) == 1:
        emb = await embeddings_service.aembed_query(texts[0])
        return [emb]
    return await embeddings_service.aembed_documents(texts)


async def index_chunks(chunks: list[dict]) -> int:
    """Index document chunks into ChromaDB.

    Args:
        chunks: List of chunk dicts with id, content, document_id, etc.

    Returns:
        Number of chunks indexed.
    """
    if not chunks:
        return 0

    try:
        collection = _get_collection()

        ids = [chunk["id"] for chunk in chunks]
        texts = [chunk["content"] for chunk in chunks]
        metadatas = [
            {
                "document_id": chunk.get("document_id", ""),
                "chunk_index": chunk.get("chunk_index", 0),
                "page_number": chunk.get("page_number") or 0,
                "section": chunk.get("section", ""),
                "token_count": chunk.get("token_count", 0),
            }
            for chunk in chunks
        ]

        embeddings = await embed_texts(texts)

        batch_size = 100
        for i in range(0, len(ids), batch_size):
            batch_ids = ids[i : i + batch_size]
            batch_texts = texts[i : i + batch_size]
            batch_meta = metadatas[i : i + batch_size]
            batch_emb = embeddings[i : i + batch_size]

            collection.upsert(
                ids=batch_ids,
                documents=batch_texts,
                metadatas=batch_meta,
                embeddings=batch_emb,
            )

        logger.info("chunks_indexed", count=len(chunks))
        return len(chunks)

    except Exception as e:
        logger.error("indexing_failed", error=str(e))
        raise RetrievalError(f"Failed to index chunks: {e}")


async def search_similar(
    query: str,
    n_results: int = 20,
    document_ids: Optional[list[str]] = None,
) -> list[dict]:
    """Search for similar chunks given a query.

    Args:
        query: The search query string.
        n_results: Number of results to return.
        document_ids: Optional list of document IDs to filter by.

    Returns:
        List of result dicts with chunk content, metadata, and score.
    """
    try:
        collection = _get_collection()

        count = collection.count()
        if count == 0:
            logger.warning("empty_collection")
            return []

        query_embeddings = await embed_texts([query])
        query_embedding = query_embeddings[0]
        n_results = min(n_results, count)

        where_filter = None
        if document_ids:
            if len(document_ids) == 1:
                where_filter = {"document_id": {"$eq": document_ids[0]}}
            else:
                where_filter = {"document_id": {"$in": document_ids}}

        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        output = []
        if results["ids"] and results["ids"][0]:
            for idx, chunk_id in enumerate(results["ids"][0]):
                distance = results["distances"][0][idx]

                score = 1.0 - distance
                output.append(
                    {
                        "chunk_id": chunk_id,
                        "content": results["documents"][0][idx],
                        "metadata": results["metadatas"][0][idx],
                        "score": round(score, 4),
                    }
                )

        logger.info("similarity_search_done", query_len=len(query), results=len(output))
        return output

    except Exception as e:
        logger.error("search_failed", error=str(e))
        raise RetrievalError(f"Search failed: {e}")


async def delete_document_chunks(document_id: str) -> int:
    """Delete all chunks for a given document from the vector store."""
    try:
        collection = _get_collection()
        collection.delete(where={"document_id": {"$eq": document_id}})
        logger.info("chunks_deleted", document_id=document_id)
        return 1
    except Exception as e:
        logger.error("delete_failed", document_id=document_id, error=str(e))
        return 0


def get_collection_stats() -> dict:
    """Get stats about the vector store collection."""
    try:
        collection = _get_collection()
        return {"total_chunks": collection.count(), "collection_name": COLLECTION_NAME}
    except Exception as e:
        logger.error("stats_failed", error=str(e))
        return {"total_chunks": 0, "collection_name": COLLECTION_NAME, "error": str(e)}
