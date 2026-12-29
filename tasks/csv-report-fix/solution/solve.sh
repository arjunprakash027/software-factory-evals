#!/usr/bin/env bash
set -euo pipefail

cat <<'EOF' > /app/src/csvreport/cli.py
"""CSV report exporter CLI."""

from __future__ import annotations

import argparse
import csv
import os
import sys
import tempfile
from pathlib import Path


def export_csv(
    in_path: Path,
    out_path: Path,
    filter_status: str | None = None,
    dedupe_key: str | None = None,
    strict: bool = False,
) -> int:
    try:
        fh = in_path.open("r", encoding="utf-8", newline="")
    except OSError as exc:
        print(f"error: cannot open input file: {exc}", file=sys.stderr)
        return 1

    with fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration:
            print("error: input CSV is empty (missing header)", file=sys.stderr)
            return 1

        if not header:
            print("error: input CSV has an empty header", file=sys.stderr)
            return 1

        status_idx: int | None = None
        if filter_status is not None:
            if "status" not in header:
                print("error: missing 'status' column for --filter-status", file=sys.stderr)
                return 1
            status_idx = header.index("status")

        key_idx: int | None = None
        if dedupe_key is not None:
            if dedupe_key not in header:
                print(f"error: missing column {dedupe_key!r} for --dedupe-key", file=sys.stderr)
                return 1
            key_idx = header.index(dedupe_key)

        expected_len = len(header)
        valid_rows: list[list[str]] = []
        for row_num, row in enumerate(reader, start=2):
            if len(row) != expected_len:
                msg = (
                    f"malformed row {row_num}: expected {expected_len} columns, "
                    f"got {len(row)}"
                )
                if strict:
                    print(f"error: {msg}", file=sys.stderr)
                    return 1
                print(f"warning: skipping {msg}", file=sys.stderr)
                continue
            valid_rows.append(row)

    # Filter before deduplicating so the first matching row per key is kept.
    if status_idx is not None:
        valid_rows = [row for row in valid_rows if row[status_idx] == filter_status]

    if key_idx is not None:
        seen: set[str] = set()
        deduped: list[list[str]] = []
        for row in valid_rows:
            key = row[key_idx]
            if key not in seen:
                seen.add(key)
                deduped.append(row)
        valid_rows = deduped

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=out_path.parent, prefix=".csvreport-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as out_fh:
            writer = csv.writer(out_fh)
            writer.writerow(header)
            writer.writerows(valid_rows)
        os.replace(tmp_name, out_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="csvreport")
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export")
    export.add_argument("--in", dest="in_path", required=True, type=Path)
    export.add_argument("--out", dest="out_path", required=True, type=Path)
    export.add_argument("--filter-status", default=None)
    export.add_argument("--dedupe-key", default=None)
    export.add_argument("--strict", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "export":
        return export_csv(
            in_path=args.in_path,
            out_path=args.out_path,
            filter_status=args.filter_status,
            dedupe_key=args.dedupe_key,
            strict=args.strict,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
EOF

cd /app
python3 -m unittest discover -s tests
