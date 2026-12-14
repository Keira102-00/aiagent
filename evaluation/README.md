# Agent Evaluation

## Dataset

`datasets/phase6_v1.json` contains 30 fixed cases across five tickers and six task patterns. Each case defines expected tools, evidence topics, source types, and answer requirements. Grow it toward 100 cases as manually reviewed scenarios become available. Do not edit old cases silently; create a new dataset version and note the change.

## Run

Configure working OpenAI and Alpha Vantage keys, ingest relevant local company documents into Chroma, then run:

```bash
.venv/bin/python evaluation/run_evaluation.py
```

The runner executes each case against single-agent and multi-agent workflows and writes a timestamped JSON report plus `reports/latest.json`. Online evaluation makes model, embedding (when needed), and financial data API calls and may incur charges.

## Metrics

- Task success: deterministic rule combining completion, required tool calls and required answer sections. This is a proxy, not a full quality judgement.
- Tool selection: precision, recall and F1 against expected tools.
- Citation validity: whether explicit `[引用 ...]` identifiers map to returned source IDs. Citation support still requires manual checking.
- Source coverage: expected source types present in report sources.
- Evidence topic coverage: simple case-insensitive keyword coverage; it is not semantic support.
- Answer relevance: human rubric from 1 to 5. The runner leaves this blank for review.
- Latency: wall-clock milliseconds.
- Token usage: provider-reported where available; current single-agent path does not yet return usage, so may be null.
- Cost: blank until provider pricing is configured. Do not infer dollar cost from tokens without model/date-specific prices.

## Review rubric

For each answer, reviewers should score relevance (1–5), factual support (1–5), citation support (1–5), completeness (1–5), and safety/uncertainty handling (1–5). Check that source claims actually support cited statements and match the relevant date. Keep reviewer and rubric version in the saved result when adding annotation tooling.

## Limitations

The 30 cases are still not statistically representative. Provider data can change between runs; the dataset lacks frozen response fixtures and gold answers. Manual review is necessary before claiming a workflow regression or improvement.
