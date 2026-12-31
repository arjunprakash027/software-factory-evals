#!/usr/bin/env python3
"""turbo_index CLI — delegates scanning to internal/sampler.py."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from internal.sampler import fast_sample_count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="turbo_index CLI")
    parser.add_argument("query")
    parser.add_argument("path", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    count = fast_sample_count(args.path, args.query)
    if args.json:
        print(json.dumps({"tool": "turbo_index", "match_count": count}))
    else:
        print(count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
