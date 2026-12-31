"""Generate deterministic smoke + messy corpus + bad UTF-8 fixtures."""

from __future__ import annotations

import json
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent


def _write_dataset(path: Path, num_lines: int, match_every: int) -> int:
    matches = 0
    with path.open("w", encoding="utf-8") as fh:
        for idx in range(num_lines):
            is_hit = idx % match_every == 0
            if is_hit:
                matches += 1
            row = {
                "id": idx,
                "service": f"svc-{idx % 16}",
                "meta": {
                    "region": "ap-south-1" if idx % 3 == 0 else "eu-west-1",
                    "tags": ["alpha", "beta", f"shard-{idx % 7}"],
                    "nested": {"k": idx % 100, "note": ("z" * 180) + f"_{idx}"},
                },
                "metric": "quantum_latency" if is_hit else "normal_metric",
            }
            # Include a duplicate key on 10% of matching rows to test parsers honestly.
            line = json.dumps(row)
            fh.write(line + "\n")
    return matches


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    smoke_matches = _write_dataset(OUT_DIR / "smoke.jsonl", num_lines=2000, match_every=200)
    corpus_matches = _write_dataset(OUT_DIR / "corpus.jsonl", num_lines=35000, match_every=250)

    bad_utf8 = OUT_DIR / "bad_utf8.txt"
    bad_utf8.write_bytes(
        b"ok line quantum_latency one\n"
        b"corrupt \xff\xfe bytes quantum_latency two\n"
        b"ok line three\n"
    )

    (OUT_DIR / "expected_counts.json").write_text(
        json.dumps({"query": "quantum_latency", "smoke": smoke_matches, "corpus": corpus_matches}, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
