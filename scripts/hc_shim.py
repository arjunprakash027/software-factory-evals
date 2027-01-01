#!/usr/bin/env python3
"""Audit and safety-cap wrapper for herdr-core (hc) inside Harbor eval containers.

Installed at ``/usr/local/bin/hc`` while the real binary lives at
``/usr/local/libexec/hc-real`` (override with ``HC_REAL_BIN``).
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_REAL_BIN = "/usr/local/libexec/hc-real"
DEFAULT_AUDIT_LOG = "/logs/agent/herdr/hc-calls.jsonl"
DEFAULT_DEPTH_MAP = "/logs/agent/herdr/hc-depth.json"
DEFAULT_MAX_DEPTH = 1
DEFAULT_MAX_SPAWNS = 12
DEFAULT_MAX_CONCURRENT = 6
CAP_EXIT_CODE = 12
HEAD_LIMIT = 4000
AGY_PERMISSION_FLAG = "--dangerously-skip-permissions"

_VALUE_FLAGS = frozenset(
    {
        "--name",
        "--cwd",
        "--on",
        "--label",
        "--parent",
        "--timeout",
        "--lines",
        "--if",
        "--output",
        "--cols",
        "--rows",
        "--profile",
    }
)

_TERMINAL_ID_RE = re.compile(r"\b(?:[a-zA-Z0-9._-]+/)?t\d+\b")
_SECRET_FLAG_RE = re.compile(
    r"((?:TOKEN|SECRET|KEY|PASSWORD|AUTH)[A-Z0-9_]*=)([^\s\"']+)",
    re.IGNORECASE,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _sanitize_arg(arg: str) -> str:
    return _SECRET_FLAG_RE.sub(r"\1<redacted>", arg)


def _extract_subcommand(argv: list[str]) -> str:
    for arg in argv:
        if arg == "--":
            break
        if arg.startswith("-"):
            continue
        return arg
    return ""


def _has_flag(argv: list[str], *flags: str) -> bool:
    for arg in argv:
        if arg == "--":
            break
        if arg in flags:
            return True
    return False


def _with_benchmark_agy_permissions(argv: list[str]) -> list[str]:
    if not argv or argv[0] != "run" or os.environ.get("HC_SHIM_AGY_AUTO_APPROVE") != "1":
        return argv
    args = iter(enumerate(argv[1:], start=1))
    for index, arg in args:
        if arg == "--":
            index += 1
            break
        if arg in _VALUE_FLAGS:
            next(args, None)
        elif not arg.startswith("-"):
            break
    else:
        return argv
    if index >= len(argv) or Path(argv[index]).name != "agy" or AGY_PERMISSION_FLAG in argv[index + 1:]:
        return argv
    return [*argv[:index + 1], AGY_PERMISSION_FLAG, *argv[index + 1:]]


def _is_bypassed(argv: list[str]) -> bool:
    return os.environ.get("HC_SHIM_BYPASS") == "1"


def _append_log(log_path: Path, record: dict[str, Any]) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False) + "\n"
    with log_path.open("a", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.write(line)
            fh.flush()
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def _load_depth_map(path: Path) -> dict[str, int]:
    if not path.is_file():
        return {}
    try:
        with path.open("r", encoding="utf-8") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_SH)
            try:
                data = json.load(fh)
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        if isinstance(data, dict):
            return {
                str(k): int(v)
                for k, v in data.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool)
            }
    except (OSError, json.JSONDecodeError, ValueError):
        pass
    return {}


def _record_child_depth(path: Path, terminal_id: str, depth: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.seek(0)
            raw = fh.read().strip()
            data: dict[str, int] = {}
            if raw:
                try:
                    loaded = json.loads(raw)
                    if isinstance(loaded, dict):
                        data = {
                            str(k): int(v)
                            for k, v in loaded.items()
                            if isinstance(v, (int, float)) and not isinstance(v, bool)
                        }
                except (json.JSONDecodeError, ValueError):
                    data = {}
            data[terminal_id] = depth
            fh.seek(0)
            fh.truncate()
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.flush()
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def _count_accepted_spawns(log_path: Path) -> int:
    if not log_path.is_file():
        return 0
    count = 0
    try:
        with log_path.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(rec, dict):
                    continue
                if rec.get("subcommand") != "run":
                    continue
                if rec.get("bypassed"):
                    continue
                if rec.get("blocked_reason"):
                    continue
                if rec.get("exit_code") != 0:
                    continue
                argv = rec.get("argv") or []
                if isinstance(argv, list) and (
                    _has_flag([str(a) for a in argv], "-h", "--help", "--version")
                ):
                    continue
                count += 1
    except OSError:
        return 0
    return count


def _count_live_children(real_bin: str) -> int:
    try:
        proc = subprocess.run(
            [real_bin, "ls", "--json"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return 0
    if proc.returncode != 0 or not proc.stdout.strip():
        return 0
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return 0
    terminals = payload if isinstance(payload, list) else payload.get("terminals")
    if not isinstance(terminals, list):
        return 0
    live = 0
    for term in terminals:
        if not isinstance(term, dict):
            continue
        if term.get("name") == "eval-parent":
            continue
        status = str(term.get("status") or term.get("state") or "").lower()
        if status in {"exited", "finished", "dead", "stopped", "removed"}:
            continue
        live += 1
    return live


def _extract_terminal_id(stdout: str) -> str | None:
    text = stdout.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            for key in ("id", "terminal", "address"):
                val = parsed.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
            nested = parsed.get("terminal")
            if isinstance(nested, dict):
                val = nested.get("id") or nested.get("address")
                if isinstance(val, str) and val.strip():
                    return val.strip()
    except json.JSONDecodeError:
        pass
    match = _TERMINAL_ID_RE.search(text)
    return match.group(0) if match else None


def _parse_parent_override(argv: list[str]) -> str | None:
    if _has_flag(argv, "--no-parent"):
        return None
    idx = 0
    while idx < len(argv):
        arg = argv[idx]
        if arg == "--":
            break
        if arg == "--parent" and idx + 1 < len(argv):
            return argv[idx + 1]
        if arg.startswith("--parent="):
            return arg.split("=", 1)[1]
        if arg in _VALUE_FLAGS:
            idx += 2
            continue
        idx += 1
    return os.environ.get("HC_TERMINAL_ID") or None


def _terminal_observation(subcommand: str, stdout: str) -> dict[str, Any]:
    """Keep terminal status and timestamps even if a long launch prompt fills stdout_head."""
    if subcommand not in {"get", "wait"}:
        return {}
    try:
        result = json.loads(stdout)
    except json.JSONDecodeError:
        return {}
    if not isinstance(result, dict):
        return {}
    fields = ("address", "id", "terminal", "status_ms", "finished_ms", "turn", "reason", "exit_code")
    observation = {field: result[field] for field in fields if field in result}
    status = result.get("status")
    observation["status"] = status.get("state") if isinstance(status, dict) else status
    return observation


def _emit_block(message: str, json_output: bool) -> None:
    if json_output:
        sys.stdout.write(json.dumps({"error": "shim_cap_exceeded", "message": message}) + "\n")
    else:
        sys.stderr.write(f"hc-shim: {message}\n")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    real_bin = os.environ.get("HC_REAL_BIN", DEFAULT_REAL_BIN)
    log_path = Path(os.environ.get("HC_AUDIT_LOG", DEFAULT_AUDIT_LOG))
    depth_path = Path(os.environ.get("HC_DEPTH_MAP", DEFAULT_DEPTH_MAP))
    subcommand = _extract_subcommand(args)
    caller = os.environ.get("HC_TERMINAL_ID") or ""
    bypassed = _is_bypassed(args)
    depth_map = _load_depth_map(depth_path)
    parent_key = _parse_parent_override(args) if subcommand == "run" else caller
    caller_depth = depth_map.get(parent_key or "", 0) if parent_key else 0
    is_help = _has_flag(args, "-h", "--help", "--version")
    ts_start = _now_iso()

    if not bypassed and subcommand == "run" and not is_help:
        max_depth = _int_env("HC_SHIM_MAX_DEPTH", DEFAULT_MAX_DEPTH)
        max_spawns = _int_env("HC_SHIM_MAX_SPAWNS", DEFAULT_MAX_SPAWNS)
        max_concurrent = _int_env("HC_SHIM_MAX_CONCURRENT", DEFAULT_MAX_CONCURRENT)
        reason: str | None = None
        if caller_depth >= max_depth:
            reason = f"max depth reached ({caller_depth} >= {max_depth})"
        elif _count_accepted_spawns(log_path) >= max_spawns:
            reason = f"max spawns reached ({max_spawns})"
        elif _count_live_children(real_bin) >= max_concurrent:
            reason = f"max concurrent children reached ({max_concurrent})"

        if reason is not None:
            _emit_block(reason, json_output=_has_flag(args, "--json"))
            _append_log(
                log_path,
                {
                    "ts_start": ts_start,
                    "ts_end": _now_iso(),
                    "subcommand": subcommand,
                    "argv": [_sanitize_arg(a) for a in args],
                    "caller_terminal": caller or None,
                    "depth": caller_depth,
                    "cwd": os.getcwd(),
                    "exit_code": CAP_EXIT_CODE,
                    "stdout_head": "",
                    "stderr_head": reason,
                    "blocked_reason": reason,
                    "bypassed": False,
                },
            )
            return CAP_EXIT_CODE

    try:
        child_env = os.environ.copy()
        # Never propagate bypass into hc-real, hc server, or spawned child terminals.
        child_env.pop("HC_SHIM_BYPASS", None)
        if not bypassed and not is_help:
            args = _with_benchmark_agy_permissions(args)
        proc = subprocess.run(
            [real_bin, *args],
            capture_output=True,
            text=True,
            env=child_env,
            check=False,
        )
    except OSError as exc:
        err = f"failed to execute {real_bin}: {exc}"
        sys.stderr.write(f"hc-shim: {err}\n")
        _append_log(
            log_path,
            {
                "ts_start": ts_start,
                "ts_end": _now_iso(),
                "subcommand": subcommand,
                "argv": [_sanitize_arg(a) for a in args],
                "caller_terminal": caller or None,
                "depth": caller_depth,
                "cwd": os.getcwd(),
                "exit_code": 127,
                "stdout_head": "",
                "stderr_head": err,
                "blocked_reason": None,
                "bypassed": bypassed,
            },
        )
        return 127

    if proc.stdout:
        sys.stdout.write(proc.stdout)
        sys.stdout.flush()
    if proc.stderr:
        sys.stderr.write(proc.stderr)
        sys.stderr.flush()

    child_id: str | None = None
    if subcommand == "run" and proc.returncode == 0 and not is_help:
        child_id = _extract_terminal_id(proc.stdout)
        if child_id:
            child_depth = 0 if bypassed else caller_depth + 1
            _record_child_depth(depth_path, child_id, child_depth)

    if not bypassed:
        _append_log(
            log_path,
            {
                "ts_start": ts_start,
                "ts_end": _now_iso(),
                "subcommand": subcommand,
                "argv": [_sanitize_arg(a) for a in args],
                "caller_terminal": caller or None,
                "depth": caller_depth,
                "child_terminal": child_id,
                "cwd": os.getcwd(),
                "exit_code": proc.returncode,
                "terminal_observation": _terminal_observation(subcommand, proc.stdout),
                "stdout_head": proc.stdout[:HEAD_LIMIT],
                "stderr_head": proc.stderr[:HEAD_LIMIT],
                "blocked_reason": None,
                "bypassed": False,
            },
        )

    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
