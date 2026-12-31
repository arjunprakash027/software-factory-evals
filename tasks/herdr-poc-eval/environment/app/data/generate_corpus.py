"""Generate deterministic local JSONL corpus and bad UTF-8 failure fixture."""

from __future__ import annotations

import json
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
NUM_LINES = 25000
MATCH_EVERY = 250  # 100 exact matches


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    corpus = OUT_DIR / "corpus.jsonl"
    with corpus.open("w", encoding="utf-8") as fh:
        for idx in range(NUM_LINES):
            marker = "quantum_latency" if idx % MATCH_EVERY == 0 else "normal_metric"
            row = {
                "id": idx,
                "service": f"svc-{idx % 12}",
                "metric": marker,
                "payload": ("x" * 220) + f"_{idx}",
            }
            fh.write(json.dumps(row) + "\n")

    bad_utf8 = OUT_DIR / "bad_utf8.txt"
    bad_utf8.write_bytes(
        b"ok line quantum_latency one\n"
        b"corrupt \xff\xfe bytes quantum_latency two\n"
        b"ok line three\n"
    )


if __name__ == "__main__":
    main()
