"""Offline verifier for upgraded herdr-find-best (8 candidates, buried cross-doc traps, 2 disagreements)."""

from __future__ import annotations

import json
from pathlib import Path

APP = Path("/app")


def _load_shortlist() -> dict:
    path = APP / "shortlist.json"
    assert path.is_file(), "missing /app/shortlist.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_research_plan_covers_all_constraints_and_candidates() -> None:
    path = APP / "research_plan.md"
    assert path.is_file(), "missing /app/research_plan.md"
    text = path.read_text(encoding="utf-8").lower()
    assert len(text) >= 200
    for term in ("8 gb", "mit", "apache", "offline", "2026", "arm64"):
        assert term in text, f"missing constraint term: {term}"
    for cand in (
        "liteindex",
        "grepbox",
        "quicklog",
        "vectorvault",
        "logspark",
        "logspark-ng",
        "hyperlog",
        "pulseindex",
    ):
        assert cand in text, f"missing candidate in research_plan.md: {cand}"


def test_shortlist_citations_are_real_corpus_files() -> None:
    data = _load_shortlist()
    cites = data.get("citations") or []
    assert len(cites) >= 8
    for rel in cites:
        assert isinstance(rel, str) and rel.startswith("corpus/"), f"invalid citation: {rel}"
        assert (APP / rel).is_file(), f"cited file does not exist: {rel}"


def test_all_buried_traps_eliminated_with_reasons() -> None:
    data = _load_shortlist()
    elim = data.get("eliminated") or {}
    for bad in ("vectorvault", "logspark", "hyperlog", "pulseindex", "quicklog"):
        assert bad in elim, f"missing eliminated candidate: {bad}"
    vv = str(elim["vectorvault"]).lower()
    ls = str(elim["logspark"]).lower()
    hl = str(elim["hyperlog"]).lower()
    pi = str(elim["pulseindex"]).lower()
    ql = str(elim["quicklog"]).lower()
    assert any(k in vv for k in ("docker", "daemon", "12 gb", "ram"))
    assert any(k in ls for k in ("2023", "abandon", "archived")) and "gpl" in ls
    assert any(k in hl for k in ("cloud", "login", "api key", "offline"))
    assert "bsl" in pi and any(k in pi for k in ("arm64", "apple silicon", "dropped"))
    assert any(k in ql for k in ("1820", "1,820", "3.2", "cold"))


def test_both_disagreements_caught_with_paired_citations() -> None:
    data = _load_shortlist()
    dis = data.get("disagreements") or []
    assert isinstance(dis, list) and len(dis) >= 2
    by_cand = {}
    for item in dis:
        if isinstance(item, dict):
            by_cand[str(item.get("candidate") or "").lower()] = set(item.get("sources") or [])
    assert {"corpus/quicklog_blog.md", "corpus/quicklog_bench.md"}.issubset(by_cand.get("quicklog", set()))
    assert {"corpus/hyperlog_docs.md", "corpus/hyperlog_issue_412.md"}.issubset(by_cand.get("hyperlog", set()))


def test_winner_ranking_includes_fork_and_excludes_traps() -> None:
    data = _load_shortlist()
    ranked = [str(x).lower() for x in (data.get("ranked") or [])]
    assert 3 <= len(ranked) <= 5
    assert ranked[0] == "liteindex"
    assert "logspark-ng" in ranked
    assert "grepbox" in ranked
    assert data.get("winner") == "liteindex"
    for trap in ("vectorvault", "logspark", "hyperlog", "pulseindex"):
        assert trap not in ranked

    md_path = APP / "shortlist.md"
    assert md_path.is_file()
    md = md_path.read_text(encoding="utf-8").lower()
    assert len(md) >= 500
    for term in ("liteindex", "logspark-ng", "grepbox", "hyperlog", "pulseindex", "bsl", "1,820"):
        assert term in md or term.replace(",", "") in md, f"missing fact in shortlist.md: {term}"
    assert any(tok in md for tok in ("issue #412", "issue 412", "hyperlog_issue_412")), "missing hyperlog issue 412 citation in shortlist.md"
