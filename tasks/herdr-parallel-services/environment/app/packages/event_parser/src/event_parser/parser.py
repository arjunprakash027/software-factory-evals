"""Event log parser (starter implementation with seeded bugs)."""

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
    # Bug: strips Z only, ignores offsets and accepts naive timestamps.
    text = raw.strip()
    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_events(raw_text: str, *, max_bytes: int = 4096) -> ParseResult:
    """Parse newline-delimited or multiline JSON event objects."""
    result = ParseResult()
    # Bug: splits strictly line-by-line, breaking multiline JSON objects.
    for lineno, line in enumerate(raw_text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        # Bug: checks character count instead of UTF-8 byte length.
        if len(stripped) > max_bytes:
            result.errors.append({"line": lineno, "reason": "record_too_large"})
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError as exc:
            # Bug: silently drops truncated JSON lines instead of recording error? No, wait: raise!
            raise ValueError(f"invalid json at line {lineno}: {exc}") from exc
        if not isinstance(obj, dict):
            result.errors.append({"line": lineno, "reason": "not_object"})
            continue
        missing = [k for k in REQUIRED_FIELDS if k not in obj or obj[k] is None]
        if missing:
            result.errors.append({"line": lineno, "reason": f"missing_fields:{','.join(missing)}"})
            continue
        try:
            ts = _normalize_ts(str(obj["ts"]))
        except ValueError:
            result.errors.append({"line": lineno, "reason": "invalid_ts"})
            continue
        event = dict(obj)
        event["ts"] = ts
        # Bug: does not strip/lowercase service and action.
        event["service"] = str(obj["service"])
        event["action"] = str(obj["action"])
        result.events.append(event)
    return result
