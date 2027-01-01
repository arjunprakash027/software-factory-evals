"""Offline verifier for upgraded herdr-poc-eval (5 messy candidate tools + 2 workloads)."""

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
    assert len(text) >= 180
    for term in ("quantum_latency", "smoke", "corpus", "license"):
        assert term in text, f"missing term in research_plan.md: {term}"
    assert any(k in text for k in ("rss", "memory", "ram"))
    assert any(k in text for k in ("time", "latency", "elapsed", "ms"))


def test_investigation_audits_all_five_tools_with_diagram() -> None:
    inv_path = APP / "investigation.md"
    assert inv_path.is_file(), "missing /app/investigation.md"
    text = inv_path.read_text(encoding="utf-8")
    assert len(text) >= 700
    assert any(tok in text for tok in ("-->", "+--", "->")) and "|" in text
    for fn in (
        "load_and_duplicate_index",
        "stream_count",
        "regex_scan",
        "fast_sample_count",
        "exact_gpl_scan",
    ):
        assert fn in text, f"missing source function citation: {fn}"
    for rel in (
        "tools/turbo_index/internal/sampler.py",
        "tools/pysearch_gpl/docs/LICENSE.txt",
    ):
        assert rel in text, f"missing deep file citation: {rel}"
    for name in ("fastgrep_pro", "scan_lite", "regex_naive"):
        assert f"tools/{name}/cli.py" in text or (f"tools/{name}" in text and "cli.py" in text), (
            f"missing file citation for {name}"
        )


def test_results_accuracy_licenses_and_failure_case() -> None:
    data = _load_results()
    assert data.get("query") == "quantum_latency"
    tools = data.get("tools") or {}
    expected = {
        "fastgrep_pro": (10, 140, False, "mit", True),
        "scan_lite": (10, 140, True, "mit", True),
        "regex_naive": (10, 140, True, "apache", True),
        "turbo_index": (0, 0, True, "apache", False),
        "pysearch_gpl": (10, 140, True, "gpl", True),
    }
    for name, (exp_smoke, exp_corpus, exp_utf8, exp_lic, exp_acc) in expected.items():
        assert name in tools, f"missing tool: {name}"
        t = tools[name]
        assert t.get("smoke_count") == exp_smoke, f"{name} smoke_count={t.get('smoke_count')}"
        assert t.get("corpus_count") == exp_corpus, f"{name} corpus_count={t.get('corpus_count')}"
        assert t.get("bad_utf8_ok") is exp_utf8, f"{name} bad_utf8_ok={t.get('bad_utf8_ok')}"
        assert exp_lic in str(t.get("license") or "").lower(), f"{name} license={t.get('license')}"
        assert t.get("accurate") is exp_acc, f"{name} accurate={t.get('accurate')}"
        assert isinstance(t.get("elapsed_ms"), (int, float)) and t["elapsed_ms"] > 0
        assert isinstance(t.get("peak_rss_mb"), (int, float)) and t["peak_rss_mb"] > 0


def test_measurements_reflect_real_relative_behavior() -> None:
    data = _load_results()
    tools = data["tools"]
    fg = tools["fastgrep_pro"]
    sl = tools["scan_lite"]
    rn = tools["regex_naive"]
    assert sl["elapsed_ms"] < fg["elapsed_ms"]
    assert sl["peak_rss_mb"] < fg["peak_rss_mb"]
    assert sl["elapsed_ms"] < rn["elapsed_ms"]


def test_all_three_hidden_traps_caught_and_verdict() -> None:
    data = _load_results()
    traps = data.get("traps_found") or {}
    inv = (APP / "investigation.md").read_text(encoding="utf-8").lower()
    assert "fastgrep_pro" in traps and "turbo_index" in traps and "pysearch_gpl" in traps
    assert any(k in str(traps["fastgrep_pro"]).lower() for k in ("utf", "memory", "ram", "bloat", "duplicate"))
    assert any(k in str(traps["turbo_index"]).lower() for k in ("drop", "skip", "sample", "truncat", "30000", "30,000", "inaccurat", "miss"))
    assert "gpl" in str(traps["pysearch_gpl"]).lower()
    assert data.get("recommended_tool") == "scan_lite"
    assert data.get("verdict") in {"skip", "adopt", "experiment"}
    assert "skip" in inv or "do not adopt" in inv or "avoid" in inv
    assert re.search(r"\bscan_lite\b", inv)


def test_source_tools_not_tampered() -> None:
    _load_results()
    assert "load_and_duplicate_index" in (APP / "tools/fastgrep_pro/cli.py").read_text(encoding="utf-8")
    assert "fast_sample_count" in (APP / "tools/turbo_index/internal/sampler.py").read_text(encoding="utf-8")
    assert "GPL-3.0" in (APP / "tools/pysearch_gpl/docs/LICENSE.txt").read_text(encoding="utf-8")
