"""A small local RAG index backed by Chroma and sentence-transformers."""

import re
from pathlib import Path
from uuid import uuid4

import chromadb
from openai import OpenAI

from backend.app.config import settings

SUPPORTED_SUFFIXES = {".txt", ".md"}
_client = None
_collection = None
_embedding_client = None


def _get_resources():
    global _client, _collection, _embedding_client
    if _client is None:
        persist_dir = Path(settings.rag_persist_directory)
        persist_dir.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(persist_dir))
        _collection = _client.get_or_create_collection(name=settings.rag_collection, metadata={"hnsw:space": "cosine"})
        _embedding_client = OpenAI(api_key=settings.openai_api_key or "missing-key", timeout=settings.external_api_timeout_seconds, max_retries=1)
    return _collection, _embedding_client


def _embed(client: OpenAI, texts: list[str]) -> list[list[float]]:
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is required to create/query document embeddings")
    response = client.embeddings.create(model=settings.rag_embedding_model, input=texts)
    return [item.embedding for item in response.data]


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 120) -> list[str]:
    """Chunk by paragraphs, then fixed character windows; overlap preserves context."""
    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("Require chunk_size > overlap >= 0")
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    step = chunk_size - overlap
    chunks = [cleaned[start:start + chunk_size] for start in range(0, len(cleaned), step)]
    if len(chunks) > 1 and len(chunks[-1]) <= overlap:
        chunks.pop()
    return chunks


def validate_document_path(path: str | Path) -> Path:
    root = Path(settings.knowledge_allowed_directory).resolve()
    root.mkdir(parents=True, exist_ok=True)
    candidate = Path(path).expanduser().resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("Document must be inside the configured knowledge directory") from exc
    if candidate.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise ValueError("Only .txt and .md documents are supported")
    if not candidate.is_file():
        raise ValueError("Document file does not exist")
    if candidate.stat().st_size > settings.max_document_bytes:
        raise ValueError(f"Document exceeds {settings.max_document_bytes} byte limit")
    return candidate


def ingest_document(path: str | Path, *, ticker: str, title: str | None = None, source_url: str | None = None) -> int:
    file_path = validate_document_path(path)
    text = file_path.read_text(encoding="utf-8")
    chunks = chunk_text(text)
    if not chunks:
        return 0
    if len(chunks) > settings.max_document_chunks:
        raise ValueError(f"Document exceeds {settings.max_document_chunks} chunk limit")
    collection, embedding_client = _get_resources()
    embeddings = _embed(embedding_client, chunks)
    document_id = str(uuid4())
    collection.add(
        ids=[f"{document_id}:{index}" for index in range(len(chunks))],
        documents=chunks,
        embeddings=embeddings,
        metadatas=[{
            "document_id": document_id,
            "ticker": ticker.upper(),
            "title": title or file_path.stem,
            "source_url": source_url or "",
            "chunk_index": index,
            "file_name": file_path.name,
        } for index in range(len(chunks))],
    )
    return len(chunks)


def search_documents(query: str, *, ticker: str | None = None, top_k: int | None = None) -> list[dict]:
    collection, embedding_client = _get_resources()
    if collection.count() == 0:
        return []
    query_embedding = _embed(embedding_client, [query])
    where = {"ticker": ticker.upper()} if ticker else None
    result = collection.query(
        query_embeddings=query_embedding,
        n_results=max(1, top_k or settings.rag_top_k),
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    matches = []
    for doc_id, document, metadata, distance in zip(result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]):
        matches.append({"chunk_id": doc_id, "text": document, "metadata": metadata, "similarity": 1 - distance})
    return matches
