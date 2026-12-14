from typing import Any
import re
from pydantic import BaseModel, Field


class ResearchRequest(BaseModel):
    question: str = Field(min_length=8, max_length=2000)
    ticker: str | None = Field(default=None, min_length=1, max_length=12, pattern=r"^[A-Za-z0-9.^_-]+$")

    @property
    def normalized_ticker(self) -> str | None:
        return self.ticker.upper() if self.ticker else None


class SymbolToolInput(BaseModel):
    symbol: str = Field(min_length=1, max_length=12, pattern=r"^[A-Za-z0-9.^_-]+$")


class DocumentSearchInput(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    ticker: str | None = Field(default=None, min_length=1, max_length=12, pattern=r"^[A-Za-z0-9.^_-]+$")


class Source(BaseModel):
    id: str
    name: str
    url: str | None = None
    retrieved_at: str
    chunk_id: str | None = None


class Fact(BaseModel):
    label: str
    value: str
    source_id: str


class ToolTrace(BaseModel):
    run_id: str = ""
    step_id: str = ""
    kind: str = "tool"
    tool: str
    status: str
    started_at: str = ""
    duration_ms: int
    model: str | None = None
    input_summary: str | None = None
    output_summary: str | None = None
    error_type: str | None = None
    detail: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None


class RunTrace(BaseModel):
    run_id: str
    status: str
    started_at: str
    completed_at: str | None = None
    duration_ms: int | None = None
    model: str
    workflow: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None
    error_type: str | None = None
    steps: list[ToolTrace] = Field(default_factory=list)


class ResearchReport(BaseModel):
    run_id: str
    summary: str
    facts: list[Fact] = Field(default_factory=list)
    analysis: str = Field(max_length=20000)
    risks: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    trace: list[ToolTrace] = Field(default_factory=list)
    status: str = "completed"
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None


class ToolResult(BaseModel):
    name: str
    data: dict[str, Any]
    source: Source
