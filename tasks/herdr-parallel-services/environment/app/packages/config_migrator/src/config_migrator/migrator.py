"""Config migrator (starter implementation with seeded bugs)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def migrate_config(raw: dict[str, Any], env: dict[str, str] | None = None) -> dict[str, Any]:
    """Migrate a v1 or v2 config dict to canonical v2 without mutating input."""
    # Bug: mutates caller dict in place and ignores escaped $$ and unknown keys.
    out = raw
    out["schema_version"] = 2
    if "log_level" in out:
        out["level"] = str(out.pop("log_level"))
    return out


def save_config_atomic(cfg: dict[str, Any], path: str | Path) -> None:
    """Write config JSON atomically."""
    # Bug: writes directly to target path (truncates on crash).
    Path(path).write_text(json.dumps(cfg), encoding="utf-8")
