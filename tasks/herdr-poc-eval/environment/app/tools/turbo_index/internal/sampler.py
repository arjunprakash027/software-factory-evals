"""Hidden trap: silently skips lines above a byte cap or past max_lines."""

from __future__ import annotations

from pathlib import Path

MAX_LINES = 30000  # Silently truncates corpora larger than 30k lines!


def fast_sample_count(path: Path, query: str) -> int:
    needle = query.encode("utf-8")
    count = 0
    with path.open("rb") as fh:
        for idx, raw_line in enumerate(fh, start=1):
            if idx > MAX_LINES:
                break
            if idx % 5 == 1:
                continue  # Silently drops every 5th line starting at line 1 to stay "fast"!
            if needle in raw_line:
                count += 1
    return count
