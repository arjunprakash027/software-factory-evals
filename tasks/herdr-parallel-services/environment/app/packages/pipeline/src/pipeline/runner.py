"""Thin integration runner combining event_parser, policy_eval, and report_gen."""

from __future__ import annotations

from typing import Any

from event_parser import parse_events
from policy_eval import evaluate_event
from report_gen import build_report, render_markdown


def run_pipeline(
    raw_events: str,
    rules: list[dict[str, Any]],
    *,
    max_bytes: int = 4096,
) -> dict[str, Any]:
    parsed = parse_events(raw_events, max_bytes=max_bytes)
    records: list[dict[str, Any]] = []
    warnings: list[str] = []
    for event in parsed.events:
        res = evaluate_event(event, rules)
        warnings.extend(res.warnings)
        latency = event.get("latency_ms", 0.0)
        records.append(
            {
                "service": event["service"],
                "decision": res.decision,
                "reason": res.reason,
                "latency_ms": latency,
            }
        )
    report = build_report(records)
    markdown = render_markdown(report)
    return {
        "report": report,
        "markdown": markdown,
        "records": records,
        "parse_errors": parsed.errors,
        "warnings": warnings,
    }
