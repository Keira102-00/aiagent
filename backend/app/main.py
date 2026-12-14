import logging
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
import re

from backend.app.config import settings
from backend.app.schemas import ResearchReport, ResearchRequest
from backend.app.rag.knowledge_base import ingest_document
from backend.app.workflows.research_graph import run_research
from backend.app.workflows.multi_agent import run_multi_agent_research
from backend.app.observability.tracing import get_run
from backend.app.services.reliability import rate_limiter

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)
app = FastAPI(title="AI Agent 股票研究 MVP", version="0.1.0", description="学习与工程演示用途，不构成投资建议。")
_runs: dict[str, ResearchReport] = {}
_frontend_file = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


@app.get("/", include_in_schema=False)
async def frontend() -> FileResponse:
    return FileResponse(_frontend_file)


@app.middleware("http")
async def apply_rate_limit(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.url.path != "/api/health":
        client_ip = request.client.host if request.client else "unknown"
        if not rate_limiter.allow(client_ip, limit=settings.rate_limit_requests, window_seconds=settings.rate_limit_window_seconds):
            return JSONResponse(status_code=429, content={"detail": "Request rate limit exceeded; retry later."})
    return await call_next(request)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.app_env}


@app.post("/api/knowledge/documents")
async def add_knowledge_document(path: str, ticker: str, title: str | None = None, source_url: str | None = None) -> dict[str, int | str]:
    """Ingest a document inside the configured allowlisted knowledge directory."""
    if not re.fullmatch(r"[A-Za-z0-9.^_-]{1,12}", ticker):
        raise HTTPException(status_code=422, detail="ticker format is invalid")
    try:
        chunks = ingest_document(path, ticker=ticker, title=title, source_url=source_url)
        return {"status": "indexed", "chunks": chunks}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.warning("Document ingestion failed error_type=%s", exc.__class__.__name__)
        raise HTTPException(status_code=502, detail="Document ingestion failed; check server logs by error type.") from exc


@app.post("/api/research", response_model=ResearchReport)
async def research(request: ResearchRequest) -> ResearchReport:
    try:
        report = await run_research(request)
        _runs[report.run_id] = report
        return report
    except Exception as exc:
        request_id = str(uuid4())
        logger.error("Research run failed request_id=%s error_type=%s", request_id, exc.__class__.__name__)
        raise HTTPException(status_code=502, detail={"request_id": request_id, "message": "Research run failed; inspect server logs using the request ID."}) from exc


@app.post("/api/research/multi-agent")
async def research_multi_agent(request: ResearchRequest) -> dict:
    """Experimental role-based workflow for Phase 4 comparison."""
    try:
        result = await run_multi_agent_research(request)
        return result
    except Exception as exc:
        request_id = str(uuid4())
        logger.error("Multi-agent research failed request_id=%s error_type=%s", request_id, exc.__class__.__name__)
        raise HTTPException(status_code=502, detail={"request_id": request_id, "message": "Multi-agent research failed; inspect server logs using the request ID."}) from exc


@app.get("/api/research/{run_id}", response_model=ResearchReport)
async def get_research(run_id: str) -> ResearchReport:
    report = _runs.get(run_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Research run not found (runs are in-memory in Phase 1)")
    return report


@app.get("/api/runs/{run_id}")
async def get_run_trace(run_id: str) -> dict:
    trace = get_run(run_id)
    if trace:
        return trace.model_dump()
    report = _runs.get(run_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Research run not found")
    return {"run_id": run_id, "status": report.status, "trace": [item.model_dump() for item in report.trace]}
