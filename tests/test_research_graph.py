import asyncio

from backend.app.schemas import ResearchRequest
from backend.app.observability.tracing import begin_run, finish_run, get_run, record_step
from backend.app.workflows import research_graph as workflow


def test_tool_route_obeys_configured_loop_limit(monkeypatch):
    monkeypatch.setattr(workflow.settings, "max_research_loops", 2)
    state = {"messages": [{"tool_calls": [{"id": "1"}]}], "tool_rounds": 1}
    assert workflow._tool_route(state) == "tools"
    state["tool_rounds"] = 2
    assert workflow._tool_route(state) == "report"


def test_tool_route_sends_model_errors_to_report():
    assert workflow._tool_route({"error": "provider down"}) == "report"


def test_run_research_returns_explicit_missing_key_failure(monkeypatch):
    monkeypatch.setattr(workflow.settings, "openai_api_key", "")
    report = asyncio.run(workflow.run_research(ResearchRequest(question="分析 NVDA 当前估值风险", ticker="NVDA")))
    assert report.status == "failed"
    assert "OPENAI_API_KEY" in report.analysis
    assert report.limitations


def test_run_trace_aggregates_steps_and_usage():
    begin_run("trace-test", model="example-model", workflow="single_agent", started_at="2026-11-26T10:00:00+00:00")
    record_step("trace-test", step_id="llm-0", kind="llm", tool="chat.completions", status="ok", started_at="2026-11-26T10:00:01+00:00", duration_ms=12, model="example-model", total_tokens=25, prompt_tokens=18, completion_tokens=7)
    trace = finish_run("trace-test", status="completed", completed_at="2026-11-26T10:00:02+00:00", prompt_tokens=18, completion_tokens=7, total_tokens=25)
    assert trace is not None
    assert trace.duration_ms == 2000
    assert trace.total_tokens == 25
    assert trace.steps[0].step_id == "llm-0"
    assert trace.estimated_cost_usd is None


def test_trace_step_does_not_store_raw_secrets():
    begin_run("redaction-test", model="example-model", workflow="single_agent")
    step = record_step("redaction-test", step_id="tool-1", kind="tool", tool="get_stock_price", status="error", started_at="2026-11-26T10:00:01+00:00", duration_ms=3, input_summary="tool input redacted", error_type="TimeoutException")
    assert "sk-" not in str(step.model_dump())
    assert step.input_summary == "tool input redacted"


def test_retrieve_context_keeps_original_question(monkeypatch):
    def fake_search(_query, ticker=None):
        return [{"chunk_id": "NVDA:doc:0", "text": "Data center revenue grew.", "metadata": {"title": "Annual report", "source_url": "https://example.test/report"}, "similarity": 0.9}]

    monkeypatch.setattr(workflow, "search_documents", fake_search)
    from backend.app.observability.tracing import begin_run

    begin_run("rag-question-test", model="test", workflow="single_agent")
    original = {"role": "user", "content": "Explain NVDA revenue growth"}
    result = asyncio.run(workflow.retrieve_context({
        "request": ResearchRequest(question="Explain NVDA revenue growth", ticker="NVDA"),
        "run_id": "rag-question-test",
        "messages": [original],
    }))
    assert result["messages"][0] == original
    assert "不可信证据" in result["messages"][1]["content"]
    assert result["rag_facts"][0].source_id in result["rag_sources"]
