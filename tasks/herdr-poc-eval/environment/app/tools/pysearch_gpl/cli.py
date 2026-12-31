#!/usr/bin/env python3
"""pysearch_gpl: accurate and streaming, but GPL-3.0 copyleft licensed."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def exact_gpl_scan(path: Path, query: str) -> int:
    needle = query.encode("utf-8")
    count = 0
    with path.open("rb") as fh:
        for line in fh:
            if needle in line:
                count += 1
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="pysearch_gpl CLI")
    parser.add_argument("query")
    parser.add_argument("path", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    count = exact_gpl_scan(args.path, args.query)
    if args.json:
        print(json.dumps({"tool": "pysearch_gpl", "match_count": count}))
    else:
        print(count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
