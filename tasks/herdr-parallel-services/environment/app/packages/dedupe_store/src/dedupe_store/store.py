"""Persistent dedupe store (starter implementation with seeded bugs)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class DedupeStore:
    def __init__(self, path: str | Path, *, max_keys: int = 1000) -> None:
        self.path = Path(path)
        self.max_keys = max_keys
        self._seen: dict[str, dict[str, Any]] = {}
        self.quarantined: list[str] = []

    def load(self) -> None:
        # Bug: crashes on corrupt JSONL lines and ignores max_keys LRU eviction.
        if not self.path.is_file():
            return
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            self._seen[rec["key"]] = rec

    def record(self, key: str, payload: dict[str, Any], *, ts: float = 0.0) -> bool:
        # Bug: ignores LRU eviction and clock-skew / timestamp comparison.
        if key in self._seen:
            return False
        entry = {"key": key, "payload": payload, "ts": ts}
        self._seen[key] = entry
        return True

    def compact(self) -> None:
        # Bug: non-atomic write and non-deterministic ordering.
        lines = [json.dumps(v) for v in self._seen.values()]
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def keys(self) -> list[str]:
        return list(self._seen.keys())
