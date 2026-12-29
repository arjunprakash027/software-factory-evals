"""CSV report CLI with seeded bugs for evaluation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def export_csv(
    in_path: Path,
    out_path: Path,
    filter_status: str | None = None,
    dedupe_key: str | None = None,
    strict: bool = False,
) -> int:
    text = in_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    header = lines[0].split(",")
    rows = [line.split(",") for line in lines[1:] if line]

    if dedupe_key is not None:
        key_idx = header.index(dedupe_key)
        seen: set[str] = set()
        deduped: list[list[str]] = []
        for row in rows:
            key = row[key_idx]
            if key not in seen:
                seen.add(key)
                deduped.append(row)
        rows = deduped

    if filter_status is not None:
        status_idx = header.index("status")
        rows = [row for row in rows if row[status_idx] == filter_status]

    if not rows:
        print("no rows to export", file=sys.stderr)
        return 1

    with out_path.open("w", encoding="utf-8") as fh:
        fh.write(",".join(header) + "\n")
        for row in rows:
            fh.write(",".join(row) + "\n")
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
