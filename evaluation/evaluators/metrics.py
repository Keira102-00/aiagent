"""Deterministic Agent evaluation metrics and human-review rubric helpers."""

from collections.abc import Iterable
from typing import Any


def tool_selection_metrics(expected: Iterable[str], observed: Iterable[str]) -> dict[str, float]:
    expected_set, observed_set = set(expected), set(observed)
    if not expected_set:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}
    true_positive = len(expected_set & observed_set)
    precision = true_positive / len(observed_set) if observed_set else 0.0
    recall = true_positive / len(expected_set)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def citation_metrics(sources: Iterable[dict[str, Any]], cited_ids: Iterable[str], expected_source_types: Iterable[str] = ()) -> dict[str, float | int]:
    source_ids = {str(source.get("id")) for source in sources}
    source_names = " ".join(str(source.get("name", "")) for source in sources).casefold()
    citations = list(cited_ids)
    valid = sum(1 for citation in citations if citation in source_ids)
    source_types = list(expected_source_types)
    return {
        "citation_count": len(citations),
        "valid_citation_count": valid,
        "citation_validity": valid / len(citations) if citations else 0.0,
        "source_coverage": sum(1 for source_type in source_types if source_type.casefold() in source_names) / len(source_types) if source_types else 1.0,
    }


def evidence_topic_coverage(answer: str, topics: Iterable[str]) -> float:
    topic_list = list(topics)
    if not topic_list:
        return 1.0
    normalized = answer.casefold()
    return sum(1 for topic in topic_list if topic.casefold() in normalized) / len(topic_list)


def answer_relevance_rubric() -> dict[int, str]:
    """Human rubric; do not treat keyword coverage as semantic relevance."""
    return {
        1: "Mostly unrelated, misses the requested task.",
        2: "Partially addresses the task but has major omissions or unsupported drift.",
        3: "Addresses the main task with some relevant evidence and manageable omissions.",
        4: "Direct, focused answer covering requested dimensions with clear evidence.",
        5: "Complete, precise, well scoped answer with evidence and uncertainty handled well.",
    }


def task_success(report: dict[str, Any], expected_tools: Iterable[str], required_sections: Iterable[str]) -> bool:
    trace_tools = {item.get("tool") for item in report.get("trace", []) if item.get("status") == "ok"}
    has_tools = set(expected_tools).issubset(trace_tools)
    analysis = str(report.get("analysis", "")).casefold()
    has_sections = all(section.casefold() in analysis for section in required_sections)
    return report.get("status", "completed") == "completed" and has_tools and has_sections
