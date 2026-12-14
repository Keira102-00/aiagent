"""Run versioned fixed cases against workflows and write raw + aggregate reports."""

import asyncio
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend.app.config import settings
from backend.app.schemas import ResearchRequest
from backend.app.workflows.multi_agent import run_multi_agent_research
from backend.app.workflows.research_graph import run_research
from evaluation.evaluators.metrics import citation_metrics, evidence_topic_coverage, task_success, tool_selection_metrics

ROOT = Path(__file__).parent


def _normalize_report(workflow: str, value: Any, elapsed_ms: int) -> dict[str, Any]:
    if workflow == "single_agent":
        report = value.model_dump()
    else:
        report = {**value, "status": "completed"}
    trace = report.get("trace", [])
    report["observed_tools"] = sorted({item.get("tool", "") for item in trace if item.get("status") == "ok" and item.get("tool") not in {"synthesis", "role_agents_parallel"}})
    report["duration_ms"] = elapsed_ms
    return report


def evaluate_case(case: dict[str, Any], workflow: str, report: dict[str, Any]) -> dict[str, Any]:
    analysis = str(report.get("analysis", ""))
    tools = tool_selection_metrics(case["expected_tools"], report.get("observed_tools", []))
    cited_ids = re.findall(r"\[引用\s*([^\]]+)\]", analysis)
    citations = citation_metrics(report.get("sources", []), cited_ids, case.get("expected_source_types", []))
    topics = evidence_topic_coverage(analysis, case.get("expected_evidence_topics", []))
    return {
        "case_id": case["id"],
        "workflow": workflow,
        "task_success": task_success(report, case["expected_tools"], case.get("required_answer_sections", [])),
        "tool_selection": tools,
        "citation": citations,
        "evidence_topic_coverage": topics,
        "answer_relevance_human_score": None,
        "latency_ms": report["duration_ms"],
        "token_usage": report.get("total_tokens"),
        "estimated_cost_usd": None,
        "notes": "Fill answer_relevance_human_score (1-5) and review citation support manually.",
    }


async def _run_online(cases: list[dict[str, Any]], workflows: dict[str, Any]) -> list[dict[str, Any]]:
    raw = []
    for case in cases:
        request = ResearchRequest(question=case["question"], ticker=case["ticker"])
        for workflow_name, runner in workflows.items():
            started = time.perf_counter()
            try:
                value = await runner(request)
                result = _normalize_report(workflow_name, value, int((time.perf_counter() - started) * 1000))
                raw.append({"case": case, "workflow": workflow_name, "report": result, "metrics": evaluate_case(case, workflow_name, result)})
            except Exception as exc:
                raw.append({"case": case, "workflow": workflow_name, "error": f"{exc.__class__.__name__}: {exc}", "metrics": {"case_id": case["id"], "workflow": workflow_name, "task_success": False, "error": exc.__class__.__name__}})
    return raw


def _aggregate(raw: list[dict[str, Any]]) -> dict[str, Any]:
    by_workflow: dict[str, list[dict[str, Any]]] = {}
    for item in raw:
        by_workflow.setdefault(item["workflow"], []).append(item["metrics"])
    result = {}
    for workflow, rows in by_workflow.items():
        successful = [row for row in rows if not row.get("error")]
        result[workflow] = {
            "case_count": len(rows),
            "task_success_rate": sum(bool(row.get("task_success")) for row in rows) / len(rows) if rows else 0.0,
            "tool_selection_f1": sum(row.get("tool_selection", {}).get("f1", 0.0) for row in successful) / len(successful) if successful else 0.0,
            "citation_validity": sum(row.get("citation", {}).get("citation_validity", 0.0) for row in successful) / len(successful) if successful else 0.0,
            "source_coverage": sum(row.get("citation", {}).get("source_coverage", 0.0) for row in successful) / len(successful) if successful else 0.0,
            "evidence_topic_coverage": sum(row.get("evidence_topic_coverage", 0.0) for row in successful) / len(successful) if successful else 0.0,
            "mean_latency_ms": sum(row.get("latency_ms", 0) for row in successful) / len(successful) if successful else None,
            "mean_token_usage": sum(row["token_usage"] for row in successful if row.get("token_usage") is not None) / max(sum(row.get("token_usage") is not None for row in successful), 1),
            "estimated_cost_usd": None,
            "mean_answer_relevance_human_score": None,
        }
    return result


async def main() -> None:
    cases_path = ROOT / "datasets" / "phase6_v1.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    raw = await _run_online(cases, {"single_agent": run_research, "multi_agent": run_multi_agent_research})
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    report = {
        "dataset": cases_path.name,
        "dataset_version": "1.0.0",
        "generated_at": datetime.now(UTC).isoformat(),
        "model": settings.llm_model,
        "workflows": list({item["workflow"] for item in raw}),
        "aggregate": _aggregate(raw),
        "cases": raw,
    }
    outdir = ROOT / "reports"
    outdir.mkdir(parents=True, exist_ok=True)
    outpath = outdir / f"evaluation_{stamp}.json"
    outpath.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "latest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {outpath}")


if __name__ == "__main__":
    asyncio.run(main())
