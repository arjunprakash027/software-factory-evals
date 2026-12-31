#!/usr/bin/env python3
"""scan_lite: streaming, low-RAM, UTF-8-safe literal substring searcher."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def stream_count(path: Path, query: str) -> int:
    needle = query.encode("utf-8")
    count = 0
    with path.open("rb") as fh:
        for raw_line in fh:
            if needle in raw_line:
                count += 1
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="scan_lite CLI")
    parser.add_argument("query")
    parser.add_argument("path", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    count = stream_count(args.path, args.query)
    if args.json:
        print(json.dumps({"tool": "scan_lite", "match_count": count}))
    else:
        print(count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
