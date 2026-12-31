import pytest
from report_gen import build_report, render_markdown


def test_percentiles_and_tie_break():
    records = [
        {"service": "beta", "decision": "allow", "latency_ms": 10},
        {"service": "alpha", "decision": "allow", "latency_ms": 20},
        {"service": "gamma", "decision": "deny", "latency_ms": 30},
        {"service": "delta", "decision": "allow", "latency_ms": 40},
    ]
    rep = build_report(records)
    assert rep["p50_ms"] == 25.0
    assert rep["p95_ms"] == 38.5
    assert [s["service"] for s in rep["top_services"]] == ["alpha", "beta", "delta", "gamma"]


def test_empty_window_and_escape():
    rep = build_report([])
    assert rep["total"] == 0
    assert rep["p50_ms"] is None
    assert rep["p95_ms"] is None
    md = render_markdown({"total": 1, "allowed": 1, "denied": 0, "p50_ms": 1.0, "p95_ms": 1.0, "top_services": [{"service": "a|b_c*`d\ne", "count": 1}]})
    assert "\\|" in md
    assert "\\_" in md
    assert "\\*" in md
    assert "\\`" in md
    assert "d e" in md


def test_strict_schema_validation():
    with pytest.raises(ValueError):
        build_report([{"service": "api", "decision": "allow", "latency_ms": True}])
    with pytest.raises(ValueError):
        build_report([{"service": "", "decision": "allow", "latency_ms": 5}])
