"""Summary report generator (starter implementation with seeded bugs)."""

from __future__ import annotations

from collections import Counter
from typing import Any


def _percentile(values: list[float], q: float) -> float:
    # Bug: nearest-index instead of linear interpolation, crashes on empty list.
    ordered = sorted(values)
    idx = int(len(ordered) * q)
    if idx >= len(ordered):
        idx = len(ordered) - 1
    return round(ordered[idx], 2)


def build_report(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate decision records into summary statistics."""
    # Bug: no strict schema validation, crashes on empty window.
    allowed = 0
    denied = 0
    latencies: list[float] = []
    counts: Counter[str] = Counter()
    for rec in records:
        if rec.get("decision") == "allow":
            allowed += 1
        else:
            denied += 1
        latencies.append(float(rec["latency_ms"]))
        counts[str(rec["service"])] += 1

    # Bug: does not break ties by ascending service name.
    top_services = [
        {"service": svc, "count": cnt}
        for svc, cnt in counts.most_common()
    ]
    return {
        "total": len(records),
        "allowed": allowed,
        "denied": denied,
        "p50_ms": _percentile(latencies, 0.50),
        "p95_ms": _percentile(latencies, 0.95),
        "top_services": top_services,
    }


def render_markdown(report: dict[str, Any], *, note: str = "") -> str:
    """Render report summary as Markdown."""
    # Bug: does not escape pipes, backticks, asterisks, underscores, or newlines.
    lines = [
        "# Service Report",
        "",
        f"- Total: {report['total']}",
        f"- Allowed: {report['allowed']}",
        f"- Denied: {report['denied']}",
        f"- p50_ms: {report['p50_ms']}",
        f"- p95_ms: {report['p95_ms']}",
        "",
        "| Service | Count |",
        "| --- | ---: |",
    ]
    for item in report["top_services"]:
        lines.append(f"| {item['service']} | {item['count']} |")
    if note:
        lines.extend(["", f"Note: {note}"])
    return "\n".join(lines) + "\n"
