"""Policy rule evaluator (starter implementation with seeded bugs)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class EvalResult:
    decision: str
    reason: str
    rule_id: str | None = None
    warnings: list[str] = field(default_factory=list)


def _match_pattern(pattern: str, value: str) -> bool:
    # Bug: does not escape regex metacharacters like `.`, `+`, `(`, `[`.
    regex = "^" + pattern.replace("*", ".*").replace("?", ".") + "$"
    return re.match(regex, value) is not None


def _match_cidr(cidr: str, src_ip: str) -> bool:
    # Bug: naive string prefix check instead of ipaddress network containment.
    prefix = cidr.split("/", 1)[0].rstrip("0.")
    return src_ip.startswith(prefix)


def evaluate_event(event: dict[str, Any], rules: list[dict[str, Any]]) -> EvalResult:
    """Evaluate a single event against policy rules."""
    src_ip = str(event.get("src_ip") or "")
    event_ts = str(event.get("ts") or "")
    service = str(event.get("service") or "")
    action = str(event.get("action") or "")

    # Bug: sorts descending by priority instead of ascending, and crashes on malformed rules.
    ordered = sorted(rules, key=lambda r: r.get("priority", 0), reverse=True)
    for rule in ordered:
        cidr = rule.get("cidr", "0.0.0.0/0")
        expires_at = rule.get("expires_at")
        # Bug: inclusive expiry (`>` instead of `>=`).
        if expires_at and event_ts > expires_at:
            continue
        if not _match_cidr(cidr, src_ip):
            continue
        if not _match_pattern(str(rule.get("service", "*")), service):
            continue
        if not _match_pattern(str(rule.get("action", "*")), action):
            continue
        return EvalResult(
            decision=rule["effect"],
            reason=f"matched:{rule.get('id', 'unnamed')}",
            rule_id=rule.get("id"),
        )
    return EvalResult(decision="deny", reason="default_deny")
