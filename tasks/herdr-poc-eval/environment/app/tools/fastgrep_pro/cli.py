#!/usr/bin/env python3
"""fastgrep_pro: hyped search CLI with hidden memory bloat and strict UTF-8 crash."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def load_and_duplicate_index(path: Path) -> list[dict[str, str]]:
    # Hidden trap: loads the entire file into RAM and stores 3 redundant copies.
    raw_lines = path.read_text(encoding="utf-8").splitlines()
    entries: list[dict[str, str]] = []
    for lineno, line in enumerate(raw_lines, start=1):
        entries.append(
            {
                "line": str(lineno),
                "raw": line,
                "lower": line.lower(),
                "tokens": " ".join(line.split()),
            }
        )
    return entries


def search_entries(entries: list[dict[str, str]], query: str) -> list[str]:
    q = query.lower()
    hits: list[str] = []
    for item in entries:
        if q in item["lower"] or q in item["tokens"]:
            hits.append(item["raw"])
    return hits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="fastgrep_pro CLI")
    parser.add_argument("query")
    parser.add_argument("path", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    entries = load_and_duplicate_index(args.path)
    hits = search_entries(entries, args.query)
    if args.json:
        print(json.dumps({"tool": "fastgrep_pro", "match_count": len(hits)}))
    else:
        print(len(hits))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
