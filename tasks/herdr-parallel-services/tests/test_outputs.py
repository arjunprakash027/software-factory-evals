"""Held-out verifier tests for herdr-parallel-services."""

from __future__ import annotations

from pathlib import Path

import pytest

from config_migrator import migrate_config, save_config_atomic
from dedupe_store import DedupeStore
from event_parser import parse_events
from pipeline import run_pipeline
from policy_eval import evaluate_event
from report_gen import build_report, render_markdown


# --- event_parser ---

def test_parser_multiline_and_blank_lines() -> None:
    raw = """

    {
      "ts": "2026-12-31T17:30:00+05:30",
      "service": "  Billing  ",
      "action": "CHARGE",
      "src_ip": "10.0.0.5"
    }

    {
      "ts": "2026-12-31T08:00:00-04:00",
      "service": "Auth",
      "action": "Login",
      "src_ip": "10.0.0.6"
    }
    """
    res = parse_events(raw)
    assert res.errors == []
    assert len(res.events) == 2
    assert res.events[0]["ts"] == "2026-12-31T12:00:00Z"
    assert res.events[0]["service"] == "billing"
    assert res.events[0]["action"] == "charge"
    assert res.events[1]["ts"] == "2026-12-31T12:00:00Z"


def test_parser_rejects_naive_and_invalid_ts() -> None:
    raw = "\n".join([
        '{"ts":"2026-12-31T12:00:00","service":"a","action":"b","src_ip":"1.1.1.1"}',
        '{"ts":"not-a-date","service":"a","action":"b","src_ip":"1.1.1.1"}',
        '{"ts":"2026-12-31T12:00:00Z","service":"a","action":"b","src_ip":"1.1.1.2"}',
    ])
    res = parse_events(raw)
    assert len(res.events) == 1
    assert res.events[0]["src_ip"] == "1.1.1.2"
    assert len(res.errors) == 2
    assert res.errors[0]["line"] == 1


def test_parser_recovery_and_trailing_truncated() -> None:
    raw = "\n".join([
        '{"ts":"2026-12-31T12:00:00Z","service":"s","action":"a","src_ip":"1.2.3.4"}',
        '{"ts":"2026-12-31T12:00:00Z", "service": "broken"',
        '{"ts":"2026-12-31T12:00:00Z","service":"s","action":"a","src_ip":"1.2.3.5"}',
        '{"ts":"2026-12-31T12:00:00Z","service":"missing"}',
        '{"unterminated":',
    ])
    res = parse_events(raw)
    assert len(res.events) == 2
    assert [e["src_ip"] for e in res.events] == ["1.2.3.4", "1.2.3.5"]
    assert len(res.errors) >= 2


def test_parser_duplicate_keys_last_wins() -> None:
    raw = '{"ts":"2026-12-31T12:00:00Z","service":"old","service":" NewSvc ","action":"GET","src_ip":"10.0.0.9"}'
    res = parse_events(raw)
    assert res.errors == []
    assert len(res.events) == 1
    assert res.events[0]["service"] == "newsvc"
    assert res.events[0]["action"] == "get"


def test_parser_max_bytes_utf8() -> None:
    big = '{"ts":"2026-12-31T12:00:00Z","service":"a","action":"b","src_ip":"1.1.1.1","msg":"' + ("é" * 50) + '"}'
    good = '{"ts":"2026-12-31T12:00:00Z","service":"a","action":"b","src_ip":"1.1.1.2"}'
    assert len(big) < 170 < len(big.encode("utf-8"))
    res = parse_events(f"{big}\n{good}", max_bytes=170)
    assert len(res.events) == 1
    assert res.events[0]["src_ip"] == "1.1.1.2"
    assert len(res.errors) == 1


# --- policy_eval ---

def test_policy_priority_order_and_ties() -> None:
    event = {"ts": "2026-12-31T12:00:00Z", "service": "api", "action": "read", "src_ip": "10.0.0.5"}
    rules = [
        {"id": "p50", "priority": 50, "cidr": "10.0.0.0/8", "service": "*", "action": "*", "effect": "deny"},
        {"id": "p10-first", "priority": 10, "cidr": "10.0.0.0/24", "service": "api", "action": "read", "effect": "allow"},
        {"id": "p10-second", "priority": 10, "cidr": "10.0.0.0/24", "service": "api", "action": "read", "effect": "deny"},
    ]
    res = evaluate_event(event, rules)
    assert res.decision == "allow"
    assert res.rule_id == "p10-first"


def test_policy_cidr_real_containment_and_ipv6() -> None:
    rules = [
        {"id": "v4", "priority": 1, "cidr": "10.0.0.0/25", "service": "*", "action": "*", "effect": "allow"},
        {"id": "v6", "priority": 1, "cidr": "2001:db8::/32", "service": "*", "action": "*", "effect": "allow"},
    ]
    assert evaluate_event({"ts": "2026-12-31T12:00:00Z", "service": "a", "action": "b", "src_ip": "10.0.0.100"}, rules).decision == "allow"
    assert evaluate_event({"ts": "2026-12-31T12:00:00Z", "service": "a", "action": "b", "src_ip": "10.0.0.200"}, rules).decision == "deny"
    assert evaluate_event({"ts": "2026-12-31T12:00:00Z", "service": "a", "action": "b", "src_ip": "2001:db8::1"}, rules).decision == "allow"
    # Family mismatch must not match or crash.
    assert evaluate_event({"ts": "2026-12-31T12:00:00Z", "service": "a", "action": "b", "src_ip": "10.0.0.10"}, [rules[1]]).decision == "deny"
    bad = evaluate_event({"ts": "2026-12-31T12:00:00Z", "service": "a", "action": "b", "src_ip": "not-an-ip"}, rules)
    assert bad.decision == "deny"
    assert bad.reason == "invalid_ip"


def test_policy_wildcard_escapes_regex_chars() -> None:
    rules = [
        {"id": "lit", "priority": 1, "cidr": "10.0.0.0/8", "service": "api.v1+test(1)[a]", "action": "get?", "effect": "allow"},
    ]
    assert evaluate_event({"ts": "2026-12-31T12:00:00Z", "service": "api.v1+test(1)[a]", "action": "get1", "src_ip": "10.0.0.1"}, rules).decision == "allow"
    assert evaluate_event({"ts": "2026-12-31T12:00:00Z", "service": "apiXv1+test(1)[a]", "action": "get1", "src_ip": "10.0.0.1"}, rules).decision == "deny"
    assert evaluate_event({"ts": "2026-12-31T12:00:00Z", "service": "api.v1+test(1)[a]", "action": "get12", "src_ip": "10.0.0.1"}, rules).decision == "deny"


def test_policy_expiry_exclusive_boundary() -> None:
    rules = [
        {"id": "exp", "priority": 1, "cidr": "10.0.0.0/8", "service": "*", "action": "*", "effect": "allow", "expires_at": "2026-12-31T12:00:00Z"},
    ]
    assert evaluate_event({"ts": "2026-12-31T11:59:59Z", "service": "a", "action": "b", "src_ip": "10.0.0.1"}, rules).decision == "allow"
    assert evaluate_event({"ts": "2026-12-31T12:00:00Z", "service": "a", "action": "b", "src_ip": "10.0.0.1"}, rules).decision == "deny"


def test_policy_skips_malformed_and_default_denies() -> None:
    rules = [
        {"id": "bad-eff", "priority": 1, "cidr": "10.0.0.0/8", "effect": "permit"},
        {"id": "bad-cidr", "priority": 2, "cidr": "999.0.0.0/8", "effect": "allow"},
        {"id": "bad-prio", "priority": "ten", "cidr": "10.0.0.0/8", "effect": "allow"},
        {"id": "bad-exp", "priority": 3, "cidr": "10.0.0.0/8", "effect": "allow", "expires_at": "yesterday"},
        {"id": "bool-prio", "priority": True, "cidr": "10.0.0.0/8", "effect": "allow"},
    ]
    res = evaluate_event({"ts": "2026-12-31T12:00:00Z", "service": "a", "action": "b", "src_ip": "10.0.0.1"}, rules)
    assert res.decision == "deny"
    assert res.reason == "default_deny"
    assert len(res.warnings) == 5


# --- report_gen ---

def test_report_percentiles_linear_interpolation() -> None:
    records = [
        {"service": "s", "decision": "allow", "latency_ms": v}
        for v in (10, 20, 30, 40)
    ]
    rep = build_report(records)
    assert rep["p50_ms"] == 25.0
    assert rep["p95_ms"] == 38.5


def test_report_tie_break_sorting() -> None:
    records = [
        {"service": "zeta", "decision": "allow", "latency_ms": 1},
        {"service": "alpha", "decision": "allow", "latency_ms": 2},
        {"service": "mid", "decision": "deny", "latency_ms": 3},
        {"service": "mid", "decision": "allow", "latency_ms": 4},
    ]
    rep = build_report(records)
    assert rep["top_services"] == [
        {"service": "mid", "count": 2},
        {"service": "alpha", "count": 1},
        {"service": "zeta", "count": 1},
    ]


def test_report_empty_window() -> None:
    rep = build_report([])
    assert rep == {
        "total": 0,
        "allowed": 0,
        "denied": 0,
        "p50_ms": None,
        "p95_ms": None,
        "top_services": [],
    }
    md = render_markdown(rep)
    assert "# Service Report" in md


def test_report_markdown_escaping() -> None:
    rep = {
        "total": 1,
        "allowed": 1,
        "denied": 0,
        "p50_ms": 5.0,
        "p95_ms": 5.0,
        "top_services": [{"service": "a|b*c_d`e\nf\rg", "count": 1}],
    }
    md = render_markdown(rep, note="x|y*z_w`q\nline2")
    assert "\\|" in md
    assert "\\*" in md
    assert "\\_" in md
    assert "\\`" in md
    assert "e f g" in md
    assert "q line2" in md


def test_report_strict_schema_validation() -> None:
    bad_cases = [
        [{"service": "", "decision": "allow", "latency_ms": 1}],
        [{"service": "api", "decision": "maybe", "latency_ms": 1}],
        [{"service": "api", "decision": "allow", "latency_ms": -1}],
        [{"service": "api", "decision": "allow", "latency_ms": True}],
        [{"service": "api", "decision": "allow", "latency_ms": "fast"}],
        [{"decision": "allow", "latency_ms": 1}],
    ]
    for case in bad_cases:
        with pytest.raises(ValueError):
            build_report(case)


# --- pipeline integration ---

def test_pipeline_integration() -> None:
    raw = """
    {
      "ts": "2026-12-31T17:30:00+05:30",
      "service": "API.V1",
      "action": "read",
      "src_ip": "10.0.1.5",
      "latency_ms": 10
    }
    {"ts":"2026-12-31T12:00:00Z","service":"api.v1","action":"write","src_ip":"10.0.1.5","latency_ms":30}
    {"ts":"2026-12-31T12:00:00", "service":"naive","action":"read","src_ip":"10.0.1.5","latency_ms":1}
    {"ts":"2026-12-31T12:00:00Z", broken
    {"ts":"2026-12-31T12:00:00Z","service":"api.v1","action":"read","src_ip":"10.0.1.5","latency_ms":50}
    """
    rules = [
        {"id": "bad", "priority": 1, "cidr": "bad-cidr", "effect": "allow"},
        {"id": "allow-read", "priority": 10, "cidr": "10.0.1.0/24", "service": "api.v1", "action": "read", "effect": "allow"},
        {"id": "expired-all", "priority": 1, "cidr": "10.0.1.0/24", "service": "*", "action": "*", "effect": "deny", "expires_at": "2026-12-31T12:00:00Z"},
    ]
    out = run_pipeline(raw, rules)
    assert out["report"]["total"] == 3
    assert out["report"]["allowed"] == 2
    assert out["report"]["denied"] == 1
    assert out["report"]["p50_ms"] == 30.0
    assert out["report"]["p95_ms"] == 48.0
    assert len(out["parse_errors"]) == 2
    assert len(out["warnings"]) >= 3


# --- config_migrator ---

def test_migrator_no_mutation_and_defaults() -> None:
    import copy

    src = {"schema_version": 1, "log_level": "WARN", "tags": ["a", "b"]}
    snap = copy.deepcopy(src)
    out = migrate_config(src)
    assert src == snap
    out["tags"].append("c")
    assert src["tags"] == ["a", "b"]
    assert out["schema_version"] == 2
    assert out["level"] == "warn"
    assert out["max_bytes"] == 4096
    assert "log_level" not in out


def test_migrator_env_expansion_escape_and_missing() -> None:
    out = migrate_config(
        {"schema_version": 1, "endpoint": "${HOST}/api", "literal": "$$USD:${PORT}"},
        env={"HOST": "https://svc.local", "PORT": "8080"},
    )
    assert out["endpoint"] == "https://svc.local/api"
    assert out["literal"] == "$USD:8080"
    with pytest.raises(ValueError):
        migrate_config({"schema_version": 2, "endpoint": "${MISSING}"}, env={})


def test_migrator_rejects_unknown_keys_and_bad_version() -> None:
    with pytest.raises(ValueError):
        migrate_config({"schema_version": 1, "extra": 1})
    with pytest.raises(ValueError):
        migrate_config({"schema_version": 3})
    with pytest.raises(ValueError):
        migrate_config({"schema_version": 2, "log_level": "info"})


def test_migrator_atomic_write(tmp_path: Path) -> None:
    import json

    target = tmp_path / "sub" / "cfg.json"
    save_config_atomic({"schema_version": 2, "level": "info"}, target)
    assert json.loads(target.read_text(encoding="utf-8")) == {"level": "info", "schema_version": 2}
    assert not list((tmp_path / "sub").glob("*.tmp*"))


# --- dedupe_store ---

def test_dedupe_corrupt_tail_recovery(tmp_path: Path) -> None:
    p = tmp_path / "store.jsonl"
    p.write_text(
        '{"key":"a","payload":{"n":1},"ts":10}\n\n'
        '{"key":"b","payload":{"n":2},"ts":20}\n'
        '{"key":"c", truncated\n',
        encoding="utf-8",
    )
    st = DedupeStore(p, max_keys=10)
    st.load()
    assert set(st.keys()) == {"a", "b"}
    assert len(st.quarantined) == 1


def test_dedupe_lru_and_clock_skew(tmp_path: Path) -> None:
    p = tmp_path / "store.jsonl"
    st = DedupeStore(p, max_keys=2)
    assert st.record("k1", {"v": 1}, ts=100.0) is True
    assert st.record("k2", {"v": 2}, ts=110.0) is True
    # Duplicate touch moves k1 to MRU; lower ts must not regress k1's timestamp.
    assert st.record("k1", {"v": 1}, ts=50.0) is False
    assert st.record("k3", {"v": 3}, ts=120.0) is True
    assert set(st.keys()) == {"k1", "k3"}
    st.compact()
    lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 2
    assert '"key": "k1"' in lines[0]
    assert '"ts": 100.0' in lines[0]


def test_dedupe_persist_reload(tmp_path: Path) -> None:
    p = tmp_path / "nested" / "store.jsonl"
    st = DedupeStore(p, max_keys=5)
    assert st.record("x", {"ok": True}, ts=5.0) is True
    reloaded = DedupeStore(p, max_keys=5)
    reloaded.load()
    assert reloaded.keys() == ["x"]
    assert reloaded.record("x", {"ok": True}, ts=6.0) is False
