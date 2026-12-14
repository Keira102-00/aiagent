from datetime import UTC, datetime
from threading import Lock
from typing import Any

from backend.app.schemas import RunTrace, ToolTrace

_runs: dict[str, RunTrace] = {}
_lock = Lock()


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def begin_run(run_id: str, *, model: str, workflow: str, started_at: str | None = None) -> RunTrace:
    trace = RunTrace(run_id=run_id, status="running", started_at=started_at or utc_now(), model=model, workflow=workflow)
    with _lock:
        _runs[run_id] = trace
    return trace


def record_step(run_id: str, *, step_id: str, kind: str, tool: str, status: str, started_at: str, duration_ms: int, **fields: Any) -> ToolTrace:
    step = ToolTrace(run_id=run_id, step_id=step_id, kind=kind, tool=tool, status=status, started_at=started_at, duration_ms=duration_ms, **fields)
    with _lock:
        run = _runs.get(run_id)
        if run:
            run.steps.append(step)
    return step


def finish_run(run_id: str, *, status: str, completed_at: str | None = None, prompt_tokens: int | None = None, completion_tokens: int | None = None, total_tokens: int | None = None, estimated_cost_usd: float | None = None, error_type: str | None = None) -> RunTrace | None:
    with _lock:
        run = _runs.get(run_id)
        if not run:
            return None
        run.status = status
        run.completed_at = completed_at or utc_now()
        run.duration_ms = max(0, int((datetime.fromisoformat(run.completed_at) - datetime.fromisoformat(run.started_at)).total_seconds() * 1000))
        run.prompt_tokens = prompt_tokens
        run.completion_tokens = completion_tokens
        run.total_tokens = total_tokens
        run.estimated_cost_usd = estimated_cost_usd
        run.error_type = error_type
        return run


def get_run(run_id: str) -> RunTrace | None:
    with _lock:
        return _runs.get(run_id)


def clear_runs() -> None:
    with _lock:
        _runs.clear()
