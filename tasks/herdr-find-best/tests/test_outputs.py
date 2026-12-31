"""Offline verifier for herdr-find-best."""

from __future__ import annotations

import json
from pathlib import Path

APP = Path("/app")


def _load_shortlist() -> dict:
    path = APP / "shortlist.json"
    assert path.is_file(), "missing /app/shortlist.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_research_plan_covers_constraints_and_candidates() -> None:
    path = APP / "research_plan.md"
    assert path.is_file(), "missing /app/research_plan.md"
    text = path.read_text(encoding="utf-8").lower()
    assert len(text) >= 120
    for term in ("8 gb", "mit", "apache", "offline", "2026"):
        assert term in text, f"missing constraint term: {term}"
    for cand in ("liteindex", "grepbox", "quicklog", "vectorvault", "logspark"):
        assert cand in text, f"missing candidate in research_plan.md: {cand}"


def test_shortlist_citations_are_real_corpus_files() -> None:
    data = _load_shortlist()
    cites = data.get("citations") or []
    assert len(cites) >= 5, "need citations covering the corpus"
    for rel in cites:
        assert isinstance(rel, str) and rel.startswith("corpus/"), f"invalid citation: {rel}"
        assert (APP / rel).is_file(), f"cited file does not exist: {rel}"


def test_eliminated_traps_with_reasons() -> None:
    data = _load_shortlist()
    elim = data.get("eliminated") or {}
    assert isinstance(elim, dict)
    assert "vectorvault" in elim and "logspark" in elim
    vv = str(elim["vectorvault"]).lower()
    ls = str(elim["logspark"]).lower()
    assert any(k in vv for k in ("docker", "daemon", "12 gb", "ram"))
    assert any(k in ls for k in ("2023", "abandon", "archived")) and "gpl" in ls


def test_disagreement_caught_between_blog_and_benchmark() -> None:
    data = _load_shortlist()
    dis = data.get("disagreements") or []
    assert isinstance(dis, list) and dis, "missing quicklog source disagreement"
    found = False
    for item in dis:
        if not isinstance(item, dict):
            continue
        if str(item.get("candidate") or "").lower() == "quicklog":
            srcs = set(item.get("sources") or [])
            if {"corpus/quicklog_blog.md", "corpus/quicklog_bench.md"}.issubset(srcs):
                found = True
    assert found, "must cite both quicklog_blog.md and quicklog_bench.md for quicklog disagreement"


def test_winner_ranking_and_markdown_report() -> None:
    data = _load_shortlist()
    ranked = [str(x).lower() for x in (data.get("ranked") or [])]
    assert 3 <= len(ranked) <= 5
    assert ranked[0] == "liteindex"
    assert data.get("winner") == "liteindex"
    assert "vectorvault" not in ranked
    assert "logspark" not in ranked

    md_path = APP / "shortlist.md"
    assert md_path.is_file(), "missing /app/shortlist.md"
    md = md_path.read_text(encoding="utf-8").lower()
    assert len(md) >= 350
    for term in ("liteindex", "grepbox", "quicklog", "vectorvault", "logspark", "1,820", "3.2 gb"):
        assert term in md or term.replace(",", "") in md, f"missing key fact in shortlist.md: {term}"
