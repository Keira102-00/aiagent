import asyncio

import pytest

from backend.app.schemas import DocumentSearchInput, ResearchRequest, SymbolToolInput
from backend.app.rag import knowledge_base
from backend.app.services.reliability import SlidingWindowRateLimiter, TTLCache, retry_async


def test_tool_input_validation_rejects_bad_symbols_and_long_queries():
    with pytest.raises(ValueError):
        SymbolToolInput(symbol="NVDA/../../secrets")
    with pytest.raises(ValueError):
        DocumentSearchInput(query="x" * 1001)
    with pytest.raises(ValueError):
        ResearchRequest(question="analyze stock", ticker="../../bad")


def test_rate_limit_sliding_window():
    limiter = SlidingWindowRateLimiter()
    assert limiter.allow("client", limit=1, window_seconds=60)
    assert not limiter.allow("client", limit=1, window_seconds=60)


def test_ttl_cache_expires():
    cache = TTLCache()
    cache.set("key", {"price": "1"}, ttl_seconds=0)
    assert cache.get("key") is None


def test_retry_only_retries_configured_transient_error():
    calls = 0

    async def operation():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise TimeoutError("temporary")
        return "ok"

    result = asyncio.run(retry_async(operation, attempts=2, retryable=(TimeoutError,), base_delay=0))
    assert result == "ok"
    assert calls == 2


def test_retry_does_not_retry_unconfigured_error():
    calls = 0

    async def operation():
        nonlocal calls
        calls += 1
        raise ValueError("bad request")

    with pytest.raises(ValueError):
        asyncio.run(retry_async(operation, attempts=4, retryable=(TimeoutError,), base_delay=0))
    assert calls == 1


def test_document_path_allowlist_blocks_path_traversal(tmp_path, monkeypatch):
    root = tmp_path / "approved"
    root.mkdir()
    outside = tmp_path / "private.txt"
    outside.write_text("secret", encoding="utf-8")
    monkeypatch.setattr(knowledge_base.settings, "knowledge_allowed_directory", str(root))
    with pytest.raises(ValueError, match="inside the configured knowledge directory"):
        knowledge_base.validate_document_path(outside)


def test_document_size_limit(tmp_path, monkeypatch):
    document = tmp_path / "large.txt"
    document.write_text("x" * 20, encoding="utf-8")
    monkeypatch.setattr(knowledge_base.settings, "knowledge_allowed_directory", str(tmp_path))
    monkeypatch.setattr(knowledge_base.settings, "max_document_bytes", 10)
    with pytest.raises(ValueError, match="byte limit"):
        knowledge_base.validate_document_path(document)


def test_frontend_page_is_served():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert "AI 股票研究助手" in response.text
