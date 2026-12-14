from pathlib import Path

import pytest

from backend.app.rag import knowledge_base
from backend.app.rag.knowledge_base import chunk_text, ingest_document, search_documents


def test_chunk_text_respects_size_overlap_and_empty_input():
    chunks = chunk_text("abcdefghij", chunk_size=6, overlap=2)
    assert chunks == ["abcdef", "efghij"]
    assert chunk_text("  \n ") == []


def test_chunk_text_rejects_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_text("some text", chunk_size=10, overlap=10)


def test_ingest_document_rejects_non_text_formats(tmp_path: Path, monkeypatch):
    from backend.app.rag import knowledge_base

    monkeypatch.setattr(knowledge_base.settings, "knowledge_allowed_directory", str(tmp_path))
    pdf = tmp_path / "report.pdf"
    pdf.write_bytes(b"not parsed in phase 3")
    with pytest.raises(ValueError, match="Only .txt and .md"):
        ingest_document(pdf, ticker="NVDA")


def test_ingest_and_search_document_with_embeddings(tmp_path: Path, monkeypatch):
    chromadb = pytest.importorskip("chromadb")
    monkeypatch.setattr(knowledge_base, "_client", None)
    monkeypatch.setattr(knowledge_base, "_collection", None)
    monkeypatch.setattr(knowledge_base, "_embedding_client", None)
    monkeypatch.setattr(knowledge_base.settings, "rag_persist_directory", str(tmp_path / "vectors"))
    monkeypatch.setattr(knowledge_base.settings, "openai_api_key", "test-key")
    monkeypatch.setattr(knowledge_base.settings, "knowledge_allowed_directory", str(tmp_path))
    monkeypatch.setattr(knowledge_base, "_embed", lambda _client, texts: [[float(len(text)), 1.0, 0.5] for text in texts])
    sample = tmp_path / "nvda.md"
    sample.write_text("NVIDIA reported data center revenue growth driven by demand for accelerated computing systems.", encoding="utf-8")
    assert ingest_document(sample, ticker="NVDA", title="Sample report", source_url="https://example.org/report") >= 1
    matches = search_documents("data center revenue growth", ticker="NVDA", top_k=1)
    assert matches
    assert "revenue" in matches[0]["text"]
    assert matches[0]["metadata"]["ticker"] == "NVDA"
