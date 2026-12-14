import json
from pathlib import Path

from evaluation.evaluators.metrics import citation_metrics, evidence_topic_coverage, task_success, tool_selection_metrics


def test_tool_selection_metrics():
    result = tool_selection_metrics(["price", "profile"], ["price", "news"])
    assert result == {"precision": 0.5, "recall": 0.5, "f1": 0.5}


def test_citation_validity_and_expected_source_coverage():
    result = citation_metrics([{"id": "chunk-1", "name": "Company Document"}], ["chunk-1", "missing"], ["company document", "global quote"])
    assert result["citation_validity"] == 0.5
    assert result["source_coverage"] == 0.5


def test_topic_coverage_and_task_success():
    assert evidence_topic_coverage("Price and valuation risk", ["price", "risk"]) == 1.0
    report = {"status": "completed", "analysis": "股价 100，估值需关注风险", "trace": [{"tool": "get_stock_price", "status": "ok"}]}
    assert task_success(report, ["get_stock_price"], ["股价", "风险"])


def test_versioned_dataset_has_thirty_well_formed_cases():
    path = Path(__file__).parents[1] / "evaluation" / "datasets" / "phase6_v1.json"
    cases = json.loads(path.read_text(encoding="utf-8"))
    assert len(cases) == 30
    assert len({case["id"] for case in cases}) == 30
    assert all({"expected_tools", "expected_evidence_topics", "required_answer_sections"} <= case.keys() for case in cases)
