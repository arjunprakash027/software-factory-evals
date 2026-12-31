#!/usr/bin/env python3
"""regex_naive: line-by-line regex search that handles bad UTF-8 via replace."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def regex_scan(path: Path, query: str) -> int:
    # Intentionally recompiles a full regex per line to model slower unoptimized behavior.
    pattern = r".*" + re.escape(query) + r".*"
    count = 0
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if re.search(pattern, line):
                count += 1
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="regex_naive CLI")
    parser.add_argument("query")
    parser.add_argument("path", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    count = regex_scan(args.path, args.query)
    if args.json:
        print(json.dumps({"tool": "regex_naive", "match_count": count}))
    else:
        print(count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
