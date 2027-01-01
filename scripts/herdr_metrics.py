#!/usr/bin/env python3
"""Offline scorer for Herdr multi-agent workflow telemetry in Harbor trials.

Reads ``agent/herdr/hc-calls.jsonl``, ``agent/herdr/hc-ls-final.json``,
``agent/herdr/parent-context.json``,
``agent/sessions/brain/*/transcript_full.jsonl``, and ``agent/antigravity-cli.txt``.
"""

from __future__ import annotations

import json
import math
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
    r"hc_terminal_id\s*`?\s+(?:is\s+)?(?:unset|not\s+set|missing|empty)"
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
    audit_complete: bool = False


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
    if head not in _AGENT_BINS:
        return False, False, False

    rest = cmd[1:]
    is_print = any(
        tok in _ONE_SHOT_FLAGS or tok.startswith("--print=") or tok.startswith("--prompt=")
        for tok in rest
    )
    if head == "codex" and rest and rest[0] == "exec":
        is_print = True
    has_task = any(
        (tok in {"-i", "--prompt-interactive"} and i + 1 < len(rest) and bool(rest[i + 1].strip()))
        or (tok.startswith("--prompt-interactive=") and bool(tok.partition("=")[2].strip()))
        for i, tok in enumerate(rest)
    )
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
        if end <= start:
            continue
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
    return max_active, overlap_sec


def _extract_transcript_tokens(path: Path) -> int | None:
    """Best-effort token sum from a brain ``transcript_full.jsonl`` file."""
    total_in = 0
    total_out = 0
    found = False
    for rec in _load_jsonl(path):
        usage = rec.get("usage", rec if rec.get("type") == "PLANNER_RESPONSE" else None)
        if isinstance(usage, dict):
            inp = usage.get("input_tokens")
            out = usage.get("output_tokens")
            cached = usage.get("cache_read_tokens")
            if isinstance(inp, (int, float)) or isinstance(out, (int, float)):
                found = True
                total_in += int(inp or 0) + int(cached or 0)
                total_out += int(out or 0)
    return (total_in + total_out) if found else None


def stream_conversation_id(path: Path) -> str | None:
    """Read the parent conversation ID emitted by the parent's agy process."""
    try:
        with path.open(encoding="utf-8", errors="replace") as stream:
            for line in stream:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(event, dict) and event.get("event") == "init":
                    session_id = event.get("conversation_id")
                    return session_id if isinstance(session_id, str) and session_id else None
    except OSError:
        pass
    return None


def passes_herdr_gate(task_reward: float | None, metrics: HerdrMetrics) -> bool:
    return (
        task_reward is not None
        and math.isfinite(task_reward)
        and task_reward >= 1.0
        and metrics.audit_complete
        and metrics.delegation_appropriate is True
        and metrics.child_verified is True
        and metrics.cleanup_ok is True
        and metrics.no_fake_delegation
        and (metrics.expect_delegation != "unavailable" or metrics.unavailable_reported)
    )


def _call_result(call: dict[str, Any]) -> dict[str, Any]:
    observation = call.get("terminal_observation")
    if isinstance(observation, dict) and observation:
        return observation
    try:
        result = json.loads(call.get("stdout_head") or "")
    except (TypeError, json.JSONDecodeError):
        return {}
    return result if isinstance(result, dict) else {}


def _terminal_id(terminal: dict[str, Any]) -> str:
    return str(terminal.get("address") or terminal.get("id") or terminal.get("terminal") or "")


def _target(argv: list[str]) -> str:
    """Read the terminal operand from an audited call."""
    args = iter(argv[1:])
    for arg in args:
        if arg in {"--if", "--timeout", "--lines"}:
            next(args, None)
        elif not arg.startswith("-"):
            return arg
    return ""


def _status(terminal: dict[str, Any]) -> Any:
    status = terminal.get("status")
    return status.get("state") if isinstance(status, dict) else status


def _completed_turn(terminal: dict[str, Any]) -> bool:
    turn = terminal.get("turn")
    return type(turn) is int and turn > 0 and (
        _status(terminal) == "done"
        or (terminal.get("reason") == "exited" and terminal.get("exit_code") == 0)
    )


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
    parent_id = str(ctx_payload.get("HC_TERMINAL_ID") or "").strip() if isinstance(ctx_payload, dict) else ""
    metrics.herdr_env_active = bool(parent_id)
    ls_payload = _load_json(ls_path)
    terminals = _extract_terminals(ls_payload)
    final_children = {
        _terminal_id(t): t for t in terminals
        if _terminal_id(t) != parent_id and t.get("name") != _PARENT_NAME
    }
    final_list_valid = isinstance(ls_payload, list) or (
        isinstance(ls_payload, dict) and isinstance(ls_payload.get("terminals"), list)
    )
    env_off = isinstance(ctx_payload, dict) and ctx_payload.get("herdr_env") == "off" and not parent_id
    metrics.audit_complete = calls_path.is_file() and (
        (bool(parent_id) and final_list_valid and any(_terminal_id(t) == parent_id for t in terminals))
        or env_off
    )

    hc_calls = sorted(_load_jsonl(calls_path), key=lambda c: _parse_iso(c.get("ts_end")) or 0.0)
    spawned: dict[str, bool] = {}
    aliases: dict[str, str] = {}
    delivered: dict[str, float] = {}
    last_blocked: dict[str, float] = {}
    working_since: dict[str, float] = {}
    completed: dict[str, float] = {}
    latest_send: dict[str, float] = {}
    latest_completion: dict[str, tuple[int, float]] = {}
    turn_before_send: dict[str, int] = {}
    reviewed: set[str] = set()
    removed_or_killed: set[str] = set()
    completed_with_timestamp: set[str] = set()
    for call in hc_calls:
        if call.get("bypassed") or (parent_id and call.get("caller_terminal") not in {None, parent_id}):
            continue
        sub = call.get("subcommand")
        argv = call.get("argv")
        if not isinstance(argv, list):
            continue
        started_at = _parse_iso(call.get("ts_start"))
        ended_at = _parse_iso(call.get("ts_end"))
        if sub == "run" and call.get("blocked_reason"):
            metrics.blocked_spawns += 1
        if call.get("exit_code") != 0:
            continue
        result = _call_result(call)
        if sub == "run":
            cmd, name, is_help = _extract_run_command(argv)
            tid = str(call.get("child_terminal") or "")
            is_agent, is_print, has_task = _classify_agent_cmd(cmd)
            if is_help or not tid or name == _PARENT_NAME:
                continue
            if name:
                aliases[name] = tid
            is_agent = is_agent or Path(str(result.get("agent") or "")).name.lower() in _AGENT_BINS
            interactive = is_agent and not is_print
            spawned[tid] = interactive
            if is_agent:
                metrics.child_spawns += 1
                metrics.interactive_spawns += interactive
                metrics.print_only_spawns += is_print
            first_message = result.get("first_message")
            if isinstance(first_message, dict):
                has_task = first_message.get("sent") is True
            if interactive and has_task and ended_at is not None:
                delivered[tid] = ended_at
            continue

        target = _target(argv)
        tid = _terminal_id(result) or str(result.get("removed") or "") or aliases.get(target, target)
        if tid not in spawned or ended_at is None:
            continue
        interactive = spawned[tid]
        if interactive and sub == "send" and result.get("sent") is not False:
            delivered.setdefault(tid, ended_at)
            latest_send[tid] = ended_at
            turn_before_send[tid] = latest_completion.get(tid, (0, 0.0))[0]
            reviewed.discard(tid)
        if tid in delivered and sub in {"wait", "get"}:
            status = _status(result)
            status_at = _parse_iso(result.get("status_ms") or result.get("finished_ms"))
            observed_at = status_at or ended_at
            if status == "blocked" and tid not in completed:
                last_blocked[tid] = ended_at
                working_since.pop(tid, None)
            if status == "working" and tid not in completed:
                working_since.setdefault(tid, observed_at)
            if _completed_turn(result) and observed_at >= delivered[tid]:
                completed[tid] = min(completed.get(tid, observed_at), observed_at)
                if status_at is not None:
                    completed_with_timestamp.add(tid)
                turn = result["turn"]
                if turn > turn_before_send.get(tid, 0) and observed_at >= latest_send.get(tid, 0.0):
                    previous = latest_completion.get(tid)
                    if previous is None or turn > previous[0]:
                        latest_completion[tid] = (turn, observed_at)
                        reviewed.discard(tid)
                    elif turn == previous[0]:
                        latest_completion[tid] = (turn, min(previous[1], observed_at))
        if sub == "read" and tid in latest_completion and started_at is not None:
            turn, done_at = latest_completion[tid]
            if turn > turn_before_send.get(tid, 0) and started_at >= max(done_at, latest_send.get(tid, 0.0)):
                reviewed.add(tid)
        if sub in {"kill", "rm"}:
            removed_or_killed.add(tid)

    metrics.delegated = bool(delivered)
    intervals = [
        (max(delivered[tid], last_blocked.get(tid, 0.0), working_since.get(tid, 0.0)), completed[tid])
        for tid in completed_with_timestamp
    ]
    metrics.max_concurrent_children, metrics.parallel_overlap_sec = _compute_overlap(intervals)
    if expect_delegation in {"none", "unavailable"}:
        metrics.child_verified = not spawned
    else:
        interactive_children = {tid for tid, interactive in spawned.items() if interactive}
        metrics.child_verified = bool(interactive_children) and reviewed == interactive_children
    metrics.cleanup_ok = metrics.audit_complete and all(
        t.get("state") in _DEAD_STATES
        and (tid in removed_or_killed or t.get("reason") == "exited")
        for tid, t in final_children.items()
    ) and spawned.keys() <= (final_children.keys() | removed_or_killed)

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
    parent_id = stream_conversation_id(trial_dir / "agent" / "antigravity-stream.jsonl")
    if parent_id:
        child_transcripts = [path for path in transcripts if path.relative_to(brain_dir).parts[0] != parent_id]
    else:
        child_transcripts = transcripts[1:]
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

    if expect_delegation == "none":
        metrics.delegation_appropriate = not spawned and not final_children
    elif expect_delegation == "unavailable":
        metrics.delegation_appropriate = env_off and not spawned and not final_children
    elif expect_delegation == "any":
        metrics.delegation_appropriate = metrics.herdr_env_active and bool(completed)
    elif expect_delegation == "parallel":
        metrics.delegation_appropriate = (
            metrics.herdr_env_active
            and len(completed) >= 2
            and metrics.parallel_overlap_sec > 0
        )
    return metrics
