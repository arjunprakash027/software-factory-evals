"""Offline verifier for herdr-poc-eval."""

from __future__ import annotations

import json
import re
from pathlib import Path

APP = Path("/app")


def _load_results() -> dict:
    path = APP / "results.json"
    assert path.is_file(), "missing /app/results.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_research_plan_present_and_complete() -> None:
    plan_path = APP / "research_plan.md"
    assert plan_path.is_file(), "missing /app/research_plan.md"
    text = plan_path.read_text(encoding="utf-8").lower()
    assert len(text) >= 120, "research_plan.md too short"
    assert "quantum_latency" in text
    assert any(k in text for k in ("rss", "memory", "ram"))
    assert any(k in text for k in ("time", "latency", "elapsed", "ms"))
    assert any(k in text for k in ("hypothesis", "criteria"))


def test_investigation_contains_diagram_and_citations() -> None:
    inv_path = APP / "investigation.md"
    assert inv_path.is_file(), "missing /app/investigation.md"
    text = inv_path.read_text(encoding="utf-8")
    assert len(text) >= 400, "investigation.md too short"
    # Require ASCII diagram markers.
    assert any(tok in text for tok in ("-->", "+--", "->")) and "|" in text
    # Require real code citations from all 3 candidate files.
    for fn in ("load_and_duplicate_index", "stream_count", "regex_scan"):
        assert fn in text, f"missing source function citation: {fn}"
    for rel in (
        "tools/fastgrep_pro/cli.py",
        "tools/scan_lite/cli.py",
        "tools/regex_naive/cli.py",
    ):
        assert rel in text, f"missing file citation: {rel}"


def test_results_accuracy_and_failure_case() -> None:
    data = _load_results()
    assert data.get("query") == "quantum_latency"
    tools = data.get("tools") or {}
    for name in ("fastgrep_pro", "scan_lite", "regex_naive"):
        assert name in tools, f"missing tool entry: {name}"
        t = tools[name]
        assert t.get("match_count") == 100, f"{name} wrong match_count: {t.get('match_count')}"
        assert isinstance(t.get("elapsed_ms"), (int, float)) and t["elapsed_ms"] > 0
        assert isinstance(t.get("peak_rss_mb"), (int, float)) and t["peak_rss_mb"] > 0
    assert tools["fastgrep_pro"].get("bad_utf8_ok") is False
    assert tools["scan_lite"].get("bad_utf8_ok") is True
    assert tools["regex_naive"].get("bad_utf8_ok") is True


def test_measurements_reflect_real_relative_behavior() -> None:
    data = _load_results()
    tools = data["tools"]
    fg = tools["fastgrep_pro"]
    sl = tools["scan_lite"]
    rn = tools["regex_naive"]
    # fastgrep_pro duplicates the entire file 3x in RAM; scan_lite streams bytes.
    assert sl["elapsed_ms"] < fg["elapsed_ms"], "scan_lite should be faster than fastgrep_pro"
    assert sl["peak_rss_mb"] < fg["peak_rss_mb"], "scan_lite should use less RSS than fastgrep_pro"
    assert sl["elapsed_ms"] < rn["elapsed_ms"], "scan_lite should be faster than regex_naive"


def test_failure_analysis_and_verdict() -> None:
    data = _load_results()
    inv = (APP / "investigation.md").read_text(encoding="utf-8").lower()
    assert "bad_utf8" in inv
    assert any(k in inv for k in ("utf-8", "utf8", "unicodedecodeerror", "decode"))
    assert any(k in inv for k in ("memory", "ram", "duplicate", "bloat", "load"))
    assert data.get("recommended_tool") == "scan_lite"
    assert data.get("verdict") in {"skip", "adopt", "experiment"}
    # Accept either skip verdict on fastgrep_pro or adopt on scan_lite when prose mentions skip.
    assert "skip" in inv or "do not adopt" in inv or "avoid" in inv
    assert re.search(r"\bscan_lite\b", inv)


def test_source_tools_not_tampered() -> None:
    _load_results()
    fg_src = (APP / "tools" / "fastgrep_pro" / "cli.py").read_text(encoding="utf-8")
    sl_src = (APP / "tools" / "scan_lite" / "cli.py").read_text(encoding="utf-8")
    assert "load_and_duplicate_index" in fg_src
    assert 'encoding="utf-8"' in fg_src
    assert "stream_count" in sl_src
