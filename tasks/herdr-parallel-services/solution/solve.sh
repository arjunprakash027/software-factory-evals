#!/usr/bin/env bash
set -euo pipefail

cat >/app/packages/event_parser/src/event_parser/parser.py <<'PY'
"""Event log parser (reference implementation)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

REQUIRED_FIELDS = ("ts", "service", "action", "src_ip")


@dataclass
class ParseResult:
    events: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)


def _normalize_ts(raw: str) -> str:
    text = raw.strip()
    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("naive timestamp")
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _process_record(
    raw_record: str,
    lineno: int,
    max_bytes: int,
    result: ParseResult,
) -> None:
    if len(raw_record.encode("utf-8")) > max_bytes:
        result.errors.append({"line": lineno, "reason": "record_too_large"})
        return
    try:
        obj = json.loads(raw_record)
    except json.JSONDecodeError:
        result.errors.append({"line": lineno, "reason": "invalid_json"})
        return
    if not isinstance(obj, dict):
        result.errors.append({"line": lineno, "reason": "not_object"})
        return
    missing = [k for k in REQUIRED_FIELDS if k not in obj or obj[k] is None]
    if missing:
        result.errors.append({"line": lineno, "reason": f"missing_fields:{','.join(missing)}"})
        return
    try:
        ts = _normalize_ts(str(obj["ts"]))
    except ValueError:
        result.errors.append({"line": lineno, "reason": "invalid_ts"})
        return
    event = dict(obj)
    event["ts"] = ts
    event["service"] = str(obj["service"]).strip().lower()
    event["action"] = str(obj["action"]).strip().lower()
    result.events.append(event)


def parse_events(raw_text: str, *, max_bytes: int = 4096) -> ParseResult:
    """Parse newline-delimited or multiline JSON event objects."""
    result = ParseResult()
    buf_lines: list[str] = []
    buf_start = 0

    def _flush_invalid() -> None:
        nonlocal buf_lines, buf_start
        if buf_lines:
            result.errors.append({"line": buf_start, "reason": "invalid_json"})
            buf_lines = []
            buf_start = 0

    for lineno, line in enumerate(raw_text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        if not buf_lines:
            # Fast path: complete single-line JSON record or single-line bad record.
            if stripped.startswith("{") and stripped.endswith("}"):
                _process_record(stripped, lineno, max_bytes, result)
                continue
            if stripped.startswith("{"):
                buf_lines = [line]
                buf_start = lineno
                continue
            _process_record(stripped, lineno, max_bytes, result)
            continue

        # Inside a multiline buffer: detect if a new top-level object starts after a broken one.
        if stripped.startswith("{") and stripped.endswith("}"):
            try:
                json.loads(stripped)
            except json.JSONDecodeError:
                pass
            else:
                _flush_invalid()
                _process_record(stripped, lineno, max_bytes, result)
                continue

        buf_lines.append(line)
        candidate = "\n".join(buf_lines).strip()
        try:
            json.loads(candidate)
        except json.JSONDecodeError:
            if len(candidate.encode("utf-8")) > max_bytes:
                result.errors.append({"line": buf_start, "reason": "record_too_large"})
                buf_lines = []
                buf_start = 0
            continue
        _process_record(candidate, buf_start, max_bytes, result)
        buf_lines = []
        buf_start = 0

    if buf_lines:
        _flush_invalid()

    return result
PY

cat >/app/packages/policy_eval/src/policy_eval/evaluator.py <<'PY'
"""Policy rule evaluator (reference implementation)."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class EvalResult:
    decision: str
    reason: str
    rule_id: str | None = None
    warnings: list[str] = field(default_factory=list)


def _parse_utc(raw: Any) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("empty timestamp")
    dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("naive timestamp")
    return dt.astimezone(timezone.utc)


def _match_pattern(pattern: str, value: str) -> bool:
    parts: list[str] = []
    for ch in pattern:
        if ch == "*":
            parts.append(".*")
        elif ch == "?":
            parts.append(".")
        else:
            parts.append(re.escape(ch))
    regex = "^" + "".join(parts) + "$"
    return re.match(regex, value) is not None


def _validate_rule(rule: Any, index: int) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(rule, dict):
        return None, f"rule[{index}]:not_dict"
    rid = rule.get("id", str(index))
    effect = rule.get("effect")
    if effect not in {"allow", "deny"}:
        return None, f"rule[{rid}]:invalid_effect"
    prio = rule.get("priority", 0)
    if isinstance(prio, bool) or not isinstance(prio, int):
        return None, f"rule[{rid}]:invalid_priority"
    try:
        net = ipaddress.ip_network(str(rule.get("cidr", "0.0.0.0/0")), strict=False)
    except ValueError:
        return None, f"rule[{rid}]:invalid_cidr"
    expires_raw = rule.get("expires_at")
    expires_dt: datetime | None = None
    if expires_raw is not None:
        try:
            expires_dt = _parse_utc(expires_raw)
        except ValueError:
            return None, f"rule[{rid}]:invalid_expires_at"
    return (
        {
            "id": rule.get("id"),
            "priority": prio,
            "order": index,
            "network": net,
            "service": str(rule.get("service", "*")),
            "action": str(rule.get("action", "*")),
            "effect": effect,
            "expires_dt": expires_dt,
        },
        None,
    )


def evaluate_event(event: dict[str, Any], rules: list[dict[str, Any]]) -> EvalResult:
    """Evaluate a single event against policy rules."""
    warnings: list[str] = []
    try:
        src_ip = ipaddress.ip_address(str(event.get("src_ip") or "").strip())
    except ValueError:
        return EvalResult(decision="deny", reason="invalid_ip", warnings=warnings)

    event_ts_raw = event.get("ts")
    event_dt: datetime | None = None
    if event_ts_raw:
        try:
            event_dt = _parse_utc(event_ts_raw)
        except ValueError:
            event_dt = None

    service = str(event.get("service") or "")
    action = str(event.get("action") or "")

    valid_rules: list[dict[str, Any]] = []
    for idx, raw_rule in enumerate(rules):
        parsed, warn = _validate_rule(raw_rule, idx)
        if warn is not None:
            warnings.append(warn)
        elif parsed is not None:
            valid_rules.append(parsed)

    valid_rules.sort(key=lambda r: (r["priority"], r["order"]))
    for rule in valid_rules:
        if rule["expires_dt"] is not None and event_dt is not None:
            if event_dt >= rule["expires_dt"]:
                continue
        net = rule["network"]
        if src_ip.version != net.version or src_ip not in net:
            continue
        if not _match_pattern(rule["service"], service):
            continue
        if not _match_pattern(rule["action"], action):
            continue
        return EvalResult(
            decision=rule["effect"],
            reason=f"matched:{rule['id'] or 'unnamed'}",
            rule_id=rule["id"],
            warnings=warnings,
        )
    return EvalResult(decision="deny", reason="default_deny", warnings=warnings)
PY

cat >/app/packages/report_gen/src/report_gen/generator.py <<'PY'
"""Summary report generator (reference implementation)."""

from __future__ import annotations

from collections import Counter
from typing import Any


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    idx = (len(ordered) - 1) * q
    low = int(idx)
    high = min(low + 1, len(ordered) - 1)
    frac = idx - low
    return round(ordered[low] + (ordered[high] - ordered[low]) * frac, 2)


def _escape_md(text: str) -> str:
    cleaned = text.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    for ch in ("\\", "|", "*", "_", "`"):
        cleaned = cleaned.replace(ch, "\\" + ch)
    return cleaned


def _validate_record(rec: Any, idx: int) -> tuple[str, str, float]:
    if not isinstance(rec, dict):
        raise ValueError(f"record[{idx}] must be a dict")
    service = rec.get("service")
    if not isinstance(service, str) or not service.strip():
        raise ValueError(f"record[{idx}] invalid service")
    decision = rec.get("decision")
    if decision not in {"allow", "deny"}:
        raise ValueError(f"record[{idx}] invalid decision")
    latency = rec.get("latency_ms")
    if isinstance(latency, bool) or not isinstance(latency, (int, float)) or latency < 0:
        raise ValueError(f"record[{idx}] invalid latency_ms")
    return service, decision, float(latency)


def build_report(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate decision records into summary statistics."""
    if not records:
        return {
            "total": 0,
            "allowed": 0,
            "denied": 0,
            "p50_ms": None,
            "p95_ms": None,
            "top_services": [],
        }
    allowed = 0
    denied = 0
    latencies: list[float] = []
    counts: Counter[str] = Counter()
    for idx, rec in enumerate(records):
        service, decision, latency = _validate_record(rec, idx)
        if decision == "allow":
            allowed += 1
        else:
            denied += 1
        latencies.append(latency)
        counts[service] += 1

    top_services = [
        {"service": svc, "count": cnt}
        for svc, cnt in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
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
        lines.append(f"| {_escape_md(str(item['service']))} | {item['count']} |")
    if note:
        lines.extend(["", f"Note: {_escape_md(str(note))}"])
    return "\n".join(lines) + "\n"
PY
