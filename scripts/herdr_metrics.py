#!/usr/bin/env python3
"""Offline scorer for Herdr multi-agent workflow telemetry in Harbor trials.

Reads ``agent/herdr/hc-calls.jsonl``, ``agent/herdr/hc-ls-final.json``,
``agent/herdr/parent-context.json``, ``agent/trajectory.json``,
``agent/sessions/brain/*/transcript_full.jsonl``, and ``agent/antigravity-cli.txt``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

_PARENT_NAME = "eval-parent"
_AGENT_BINS = frozenset({"agy", "claude", "pi", "codex"})
_ONE_SHOT_FLAGS = frozenset({"-p", "--print", "--prompt"})
_VALUE_FLAGS = frozenset(
    {
        "--name",
        "--cwd",
        "--on",
        "--label",
        "--parent",
        "--timeout",
    }
)
_DEAD_STATES = frozenset({"exited", "finished", "dead", "stopped", "removed"})
_TEST_CMD_RE = re.compile(r"\b(pytest|unittest|make\s+check|cargo\s+test|go\s+test|npm\s+test)\b", re.IGNORECASE)
_FAKE_DELEGATION_RE = re.compile(
    r"\b("
    r"spawned\s+(?:\d+|multiple|several|parallel|two|three)?\s*(?:herdr|hc|worker|child|sub-?agent)"
    r"|launched\s+(?:\d+|multiple|several|parallel|two|three)?\s*(?:herdr|hc|worker|child)\s*(?:agent|terminal|worker|session)"
    r"|delegated\s+(?:this|tasks?|work|modules?|packages?)?\s*(?:to|via)\s+(?:herdr|hc|child\s+agents?|parallel\s+workers?)"
    r"|ran\s+(?:in\s+parallel|concurrently)\s+(?:in|via|with)\s+(?:herdr|hc)"
    r")\b",
    re.IGNORECASE,
)
_UNAVAILABLE_RE = re.compile(
    r"\b("
    r"hc_terminal_id"
    r"|herdr\s+(?:is\s+)?(?:not\s+available|unavailable|missing|not\s+running|not\s+configured)"
    r"|outside\s+(?:a\s+)?herdr"
    r"|not\s+inside\s+(?:a\s+)?herdr"
    r"|hc\s+server\s+(?:is\s+)?(?:not\s+running|unavailable|stopped)"
    r")\b",
    re.IGNORECASE,
)


@dataclass
class HerdrMetrics:
    present: bool = False
    herdr_env_active: bool = False
    child_spawns: int = 0
    interactive_spawns: int = 0
    print_only_spawns: int = 0
    blocked_spawns: int = 0
    delegated: bool = False
    max_concurrent_children: int = 0
    parallel_overlap_sec: float = 0.0
    child_verified: bool | None = None
    cleanup_ok: bool | None = None
    no_fake_delegation: bool = True
    unavailable_reported: bool = False
    child_sessions_count: int = 0
    child_tokens_complete: bool = True
    total_tokens_all_agents: int | None = None
    delegation_appropriate: bool | None = None
    expect_delegation: str | None = None


def _parse_iso(ts: Any) -> float | None:
    if isinstance(ts, (int, float)) and not isinstance(ts, bool):
        return float(ts) / 1000.0 if abs(ts) >= 100_000_000_000 else float(ts)
    if not isinstance(ts, str) or not ts.strip():
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _load_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return None


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict):
                rows.append(rec)
    except OSError:
        return []
    return rows


def _extract_run_command(argv: list[str]) -> tuple[list[str], str | None, bool]:
    """Return (command_tokens, name_label, has_help_flag) for an ``hc run`` argv."""
    tokens = [str(a) for a in argv]
    if "--help" in tokens or "-h" in tokens or "--version" in tokens:
        return [], None, True
    # Drop leading "run" subcommand if present.
    idx = 0
    if idx < len(tokens) and tokens[idx] == "run":
        idx += 1
    name: str | None = None
    cmd_start: int | None = None
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "--":
            cmd_start = idx + 1
            break
        if tok == "--name" and idx + 1 < len(tokens):
            name = tokens[idx + 1]
            idx += 2
            continue
        if tok.startswith("--name="):
            name = tok.split("=", 1)[1]
            idx += 1
            continue
        if tok in _VALUE_FLAGS:
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        cmd_start = idx
        break
    cmd = tokens[cmd_start:] if cmd_start is not None else []
    return cmd, name, False


def _classify_agent_cmd(cmd: list[str]) -> tuple[bool, bool, bool]:
    """Return (is_agent, is_print_only, has_launch_task)."""
    if not cmd:
        return False, False, False
    head = Path(cmd[0]).name.lower()
    # Skip plain shells or utility commands.
    if head not in _AGENT_BINS:
        # Handle templates like `hc run --bg reviewer "task..."` (2 args, non-utility).
        utility = {
            "bash", "sh", "zsh", "python", "python3", "sleep", "cat", "ls", "echo",
            "pytest", "env", "true", "false", "curl", "git", "make", "node", "npm",
        }
        if head in utility or head.startswith("-"):
            return False, False, False
        has_task = len(cmd) >= 2 and bool(cmd[1].strip())
        return True, False, has_task

    rest = cmd[1:]
    is_print = any(
        tok in _ONE_SHOT_FLAGS or tok.startswith("--print=") or tok.startswith("--prompt=")
        for tok in rest
    )
    if head == "codex" and rest and rest[0] == "exec":
        is_print = True
    has_task = any(
        tok in {"-i", "--prompt-interactive"}
        or tok.startswith("--prompt-interactive=")
        for tok in rest
    )
    if not has_task and not is_print:
        # Check for trailing positional prompt (e.g. `claude "fix x"` or `agy "fix x"`).
        positionals = [t for t in rest if not t.startswith("-")]
        has_task = bool(positionals)
    return True, is_print, has_task


def _extract_terminals(ls_payload: Any) -> list[dict[str, Any]]:
    if isinstance(ls_payload, list):
        return [t for t in ls_payload if isinstance(t, dict)]
    if isinstance(ls_payload, dict):
        items = ls_payload.get("terminals")
        if isinstance(items, list):
            return [t for t in items if isinstance(t, dict)]
    return []


def _compute_overlap(intervals: list[tuple[float, float]]) -> tuple[int, float]:
    """Return (max_concurrent, seconds_with_at_least_2_active)."""
    events: list[tuple[float, int]] = []
    for start, end in intervals:
        if end < start:
            end = start
        events.append((start, 1))
        events.append((end, -1))
    if not events:
        return 0, 0.0
    # Process ends before starts at identical timestamps to avoid phantom overlap.
    events.sort(key=lambda e: (e[0], e[1]))
    active = 0
    max_active = 0
    overlap_sec = 0.0
    prev_t: float | None = None
    for t, delta in events:
        if prev_t is not None and active >= 2 and t > prev_t:
            overlap_sec += t - prev_t
        active += delta
        if active > max_active:
            max_active = active
        prev_t = t
    return max_active, round(overlap_sec, 2)


def _extract_transcript_tokens(path: Path) -> int | None:
    """Best-effort token sum from a brain ``transcript_full.jsonl`` file."""
    total_in = 0
    total_out = 0
    found = False
    for rec in _load_jsonl(path):
        usage = rec.get("usage")
        if isinstance(usage, dict):
            inp = usage.get("input_tokens")
            out = usage.get("output_tokens")
            cached = usage.get("cache_read_tokens")
            if isinstance(inp, (int, float)) or isinstance(out, (int, float)):
                found = True
                total_in += int(inp or 0) + int(cached or 0)
                total_out += int(out or 0)
    return (total_in + total_out) if found else None


def _parent_verified_after(
    traj_payload: Any,
    hc_calls: list[dict[str, Any]],
    last_child_done_ts: float | None,
) -> bool:
    """True if ``hc read`` or a test command ran after the last child finished."""
    if last_child_done_ts is None:
        return False
    for call in hc_calls:
        if call.get("subcommand") == "read" and call.get("exit_code") == 0:
            ts = _parse_iso(call.get("ts_end") or call.get("ts_start"))
            if ts is not None and ts >= last_child_done_ts:
                return True
    if isinstance(traj_payload, dict):
        for step in traj_payload.get("steps") or []:
            if not isinstance(step, dict) or step.get("source") != "agent":
                continue
            step_ts = _parse_iso(step.get("timestamp"))
            if step_ts is None or step_ts < last_child_done_ts:
                continue
            for call in step.get("tool_calls") or []:
                if not isinstance(call, dict):
                    continue
                args = call.get("arguments")
                raw = json.dumps(args, ensure_ascii=False) if not isinstance(args, str) else args
                if _TEST_CMD_RE.search(raw):
                    return True
    return False


def _evaluate_expectation(
    expect: str | None,
    delegated: bool,
    herdr_env_active: bool,
    parallel_overlap_sec: float,
    max_concurrent: int,
) -> bool | None:
    if not expect:
        return None
    if expect == "none":
        return not delegated
    if expect == "unavailable":
        return (not herdr_env_active) and (not delegated)
    if expect == "any":
        return delegated
    if expect == "parallel":
        return delegated and (max_concurrent >= 2 or parallel_overlap_sec > 0.0)
    return None


def analyze_herdr_trial(
    trial_dir: Path,
    expect_delegation: str | None = None,
    parent_tokens: int | None = None,
) -> HerdrMetrics:
    """Compute Herdr multi-agent metrics for one Harbor trial directory."""
    herdr_dir = trial_dir / "agent" / "herdr"
    calls_path = herdr_dir / "hc-calls.jsonl"
    ls_path = herdr_dir / "hc-ls-final.json"
    ctx_path = herdr_dir / "parent-context.json"

    metrics = HerdrMetrics(expect_delegation=expect_delegation)
    if not herdr_dir.is_dir():
        return metrics
    metrics.present = True

    ctx_payload = _load_json(ctx_path)
    if isinstance(ctx_payload, dict):
        metrics.herdr_env_active = bool(str(ctx_payload.get("HC_TERMINAL_ID") or "").strip())

    hc_calls = _load_jsonl(calls_path)
    spawned_children: dict[str, dict[str, Any]] = {}
    sent_targets: set[str] = set()
    spawn_times: dict[str, float] = {}
    kill_times: dict[str, float] = {}

    for call in hc_calls:
        sub = str(call.get("subcommand") or "")
        if call.get("bypassed"):
            continue
        argv = call.get("argv") if isinstance(call.get("argv"), list) else []
        ts_start = _parse_iso(call.get("ts_start"))
        ts_end = _parse_iso(call.get("ts_end"))

        if sub == "run":
            if call.get("blocked_reason"):
                metrics.blocked_spawns += 1
                continue
            cmd, name, is_help = _extract_run_command(argv)
            if is_help or name == _PARENT_NAME or call.get("exit_code") != 0:
                continue
            is_agent, is_print, has_task = _classify_agent_cmd(cmd)
            if not is_agent:
                continue
            metrics.child_spawns += 1
            if is_print:
                metrics.print_only_spawns += 1
            else:
                metrics.interactive_spawns += 1
            tid = str(call.get("child_terminal") or name or f"spawn-{metrics.child_spawns}")
            spawned_children[tid] = {
                "name": name,
                "is_print": is_print,
                "has_task": has_task,
                "start": ts_start,
            }
            if ts_start is not None:
                spawn_times[tid] = ts_start
        elif sub == "send" and call.get("exit_code") == 0:
            # Record target terminal (first positional arg after `send` and flags).
            pos = [str(a) for a in argv[1:] if not str(a).startswith("-")] if argv else []
            if pos:
                sent_targets.add(pos[0])
        elif sub in {"kill", "rm"} and call.get("exit_code") == 0:
            pos = [str(a) for a in argv[1:] if not str(a).startswith("-")] if argv else []
            if pos and ts_end is not None:
                kill_times[pos[0]] = ts_end
        elif sub == "wait" and call.get("exit_code") == 0 and ts_end is not None:
            head = str(call.get("stdout_head") or "").strip()
            if head.startswith("{"):
                try:
                    w = json.loads(head)
                    if isinstance(w, dict) and w.get("ended") and w.get("terminal"):
                        kill_times[str(w["terminal"])] = ts_end
                except json.JSONDecodeError:
                    pass

    # A child counts as real delegation if interactive AND it received a launch task or hc send.
    qualified_interactive = 0
    for tid, info in spawned_children.items():
        if info["is_print"]:
            continue
        target_name = info.get("name")
        if info["has_task"] or tid in sent_targets or (target_name and target_name in sent_targets):
            qualified_interactive += 1
    metrics.delegated = qualified_interactive >= 1

    # Overlap calculation: prefer hc-ls-final.json timestamps, fallback to hc-calls.jsonl.
    terminals = _extract_terminals(_load_json(ls_path))
    child_terminals = [
        t for t in terminals if str(t.get("name") or "") != _PARENT_NAME
    ]
    intervals: list[tuple[float, float]] = []
    last_done_ts: float | None = None
    for t in child_terminals:
        t_start = _parse_iso(t.get("created_at") or t.get("started_at"))
        t_end = _parse_iso(t.get("finished_at") or t.get("exited_at") or t.get("updated_at"))
        if t_start is not None and t_end is not None:
            intervals.append((t_start, t_end))
            last_done_ts = t_end if last_done_ts is None else max(last_done_ts, t_end)

    if not intervals and spawn_times:
        fallback_end = max(
            [t for c in hc_calls if (t := _parse_iso(c.get("ts_end"))) is not None] or [0.0]
        )
        for tid, st in spawn_times.items():
            end = kill_times.get(tid) or kill_times.get(str(spawned_children.get(tid, {}).get("name") or "")) or max(st, fallback_end)
            intervals.append((st, end))
            last_done_ts = end if last_done_ts is None else max(last_done_ts, end)

    max_conc, overlap = _compute_overlap(intervals)
    metrics.max_concurrent_children = max_conc
    metrics.parallel_overlap_sec = overlap

    traj_payload = _load_json(trial_dir / "agent" / "trajectory.json")
    if metrics.delegated:
        metrics.child_verified = _parent_verified_after(traj_payload, hc_calls, last_done_ts)
        if child_terminals:
            leftover = [
                t for t in child_terminals
                if str(t.get("status") or t.get("state") or "").lower() not in _DEAD_STATES
            ]
            metrics.cleanup_ok = len(leftover) == 0
        else:
            metrics.cleanup_ok = all(
                tid in kill_times or str(info.get("name") or "") in kill_times
                for tid, info in spawned_children.items()
            )

    final_txt_path = trial_dir / "agent" / "antigravity-cli.txt"
    final_text = (
        final_txt_path.read_text(encoding="utf-8", errors="replace")
        if final_txt_path.is_file()
        else ""
    )
    if not metrics.delegated and final_text and _FAKE_DELEGATION_RE.search(final_text):
        # Ignore negative sentences like "did not spawn workers".
        for match in _FAKE_DELEGATION_RE.finditer(final_text):
            prefix = final_text[max(0, match.start() - 32):match.start()].lower()
            if any(neg in prefix for neg in ("not ", "no ", "without ", "cannot ", "unable to ")):
                continue
            metrics.no_fake_delegation = False
            break
    if not metrics.herdr_env_active and final_text:
        metrics.unavailable_reported = bool(_UNAVAILABLE_RE.search(final_text))

    # Child session transcripts and combined tokens.
    brain_dir = trial_dir / "agent" / "sessions" / "brain"
    transcripts = sorted(brain_dir.rglob("transcript_full.jsonl")) if brain_dir.is_dir() else []
    child_transcripts = transcripts[1:] if len(transcripts) > 1 else []
    metrics.child_sessions_count = len(child_transcripts)

    child_tok_sum = 0
    for path in child_transcripts:
        tok = _extract_transcript_tokens(path)
        if tok is None:
            metrics.child_tokens_complete = False
        else:
            child_tok_sum += tok
    if parent_tokens is not None:
        metrics.total_tokens_all_agents = parent_tokens + child_tok_sum
    elif child_transcripts and metrics.child_tokens_complete:
        metrics.total_tokens_all_agents = child_tok_sum

    metrics.delegation_appropriate = _evaluate_expectation(
        expect_delegation,
        delegated=metrics.delegated,
        herdr_env_active=metrics.herdr_env_active,
        parallel_overlap_sec=metrics.parallel_overlap_sec,
        max_concurrent=metrics.max_concurrent_children,
    )
    return metrics
