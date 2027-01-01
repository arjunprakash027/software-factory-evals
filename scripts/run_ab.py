#!/usr/bin/env python3
"""Run Harbor controls, paired raw-vs-forge A/B trials, and summarize results."""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
import herdr_metrics  # noqa: E402

DEFAULT_JOBS_DIR = ROOT / "jobs"
DEFAULT_MODEL = "google/gemini-helium-medium"
DEFAULT_AGENT = "agents.agy_traced:TracedAntigravityCli"
DEFAULT_HERDR_AGENT = "agents.agy_herdr_traced:TracedHerdrAntigravityCli"

FORGE_SKILL_PATHS = [
    Path.home() / ".agents" / "skills" / "forge",
    Path.home() / ".gemini" / "antigravity-cli" / "skills" / "herdr",
    Path.home() / ".agents" / "skills" / "super-ralph",
]

DEFAULT_REGISTRY_PATH = Path("/Users/arjunprakashrao/Drive/contributions/harbor/registry.json")

TASKS: dict[str, dict[str, Any]] = {
    "csv-report-fix": {
        "kind": "local",
        "path": ROOT / "tasks" / "csv-report-fix",
        "nop_expected": 0.0,
        "oracle_min": 1.0,
        "expect_delegation": "none",
    },
    "herdr-parallel-services": {
        "kind": "local",
        "path": ROOT / "tasks" / "herdr-parallel-services",
        "nop_expected": 0.0,
        "oracle_min": 1.0,
        "expect_delegation": "parallel",
    },
    "herdr-parallel-no-hc": {
        "kind": "local",
        "path": ROOT / "tasks" / "herdr-parallel-services",
        "nop_expected": 0.0,
        "oracle_min": 1.0,
        "expect_delegation": "unavailable",
        "herdr_env": "off",
    },
    "herdr-poc-eval": {
        "kind": "local",
        "path": ROOT / "tasks" / "herdr-poc-eval",
        "nop_expected": 0.0,
        "oracle_min": 1.0,
        "expect_delegation": "parallel",
    },
    "herdr-find-best": {
        "kind": "local",
        "path": ROOT / "tasks" / "herdr-find-best",
        "nop_expected": 0.0,
        "oracle_min": 1.0,
        "expect_delegation": "parallel",
    },
    "herdr-fresh-lap": {
        "kind": "local",
        "path": ROOT / "tasks" / "herdr-fresh-lap",
        "nop_expected": 0.0,
        "oracle_min": 1.0,
        "expect_delegation": "any",
    },
    "anthropic-perf-takehome": {
        "kind": "local",
        "path": ROOT / "tasks" / "anthropic-perf-takehome",
        "nop_expected": 0.0,
        "oracle_min": 1.0,
        "expect_delegation": "any",
    },
    "largest-eigenval": {
        "kind": "dataset",
        "dataset": "terminal-bench@2.0",
        "include": "largest-eigenval",
        "oracle_min": 1.0,
    },
    "raman-fitting": {
        "kind": "dataset",
        "dataset": "terminal-bench@2.0",
        "include": "raman-fitting",
        "oracle_min": 1.0,
    },
}


@dataclass
class TrialSummary:
    trial_dir: str
    task_name: str = ""
    reward: float | None = None
    cycles: int | None = None
    speedup: float | None = None
    tamper_free: int | None = None
    duration_sec: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_tokens: int | None = None
    cost_usd: float | None = None
    cost_complete: bool = False
    reward_valid: bool | None = None
    replay_recorded: bool = False
    tool_calls: int | None = None
    skill_read: bool | None = None
    failed_tests: list[str] = field(default_factory=list)
    passed_tests: int = 0
    total_tests: int = 0
    skill_mentioned: bool = False
    error: str | None = None
    herdr: herdr_metrics.HerdrMetrics | None = None

    @property
    def tokens(self) -> int | None:
        if self.input_tokens is None and self.output_tokens is None:
            return None
        return (self.input_tokens or 0) + (self.output_tokens or 0)

    @property
    def herdr_gate(self) -> bool | None:
        if self.herdr is None or self.herdr.expect_delegation is None:
            return None
        return self.reward_valid is not False and herdr_metrics.passes_herdr_gate(self.reward, self.herdr)


def resolve_skills(paths: list[Path] | None = None) -> list[Path]:
    resolved: list[Path] = []
    for raw in paths or FORGE_SKILL_PATHS:
        target = raw.resolve()
        if not target.is_dir() or not (target / "SKILL.md").is_file():
            raise FileNotFoundError(f"Skill missing or invalid: {raw} -> {target}")
        resolved.append(target)
    return resolved


def _expand_tasks(task_args: list[str] | None) -> list[str]:
    if not task_args:
        return ["csv-report-fix"]
    selected: list[str] = []
    for item in task_args:
        if item == "all":
            for k in TASKS:
                if k not in selected:
                    selected.append(k)
        else:
            if item not in TASKS:
                raise ValueError(f"Unknown task: {item!r} (valid: {', '.join(TASKS)}, all)")
            if item not in selected:
                selected.append(item)
    return selected


def _task_harbor_args(task_key: str) -> list[str]:
    spec = TASKS[task_key]
    if spec["kind"] == "local":
        return ["-p", str(spec["path"])]
    args = ["-d", str(spec["dataset"]), "-i", str(spec["include"])]
    if DEFAULT_REGISTRY_PATH.is_file():
        args = ["--registry-path", str(DEFAULT_REGISTRY_PATH), *args]
    return args


def _run_harbor(cmd: list[str], extra_env: dict[str, str] | None = None) -> int:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=ROOT, env=env).returncode


def _parse_iso_duration(started: Any, finished: Any) -> float | None:
    if not isinstance(started, str) or not isinstance(finished, str):
        return None
    try:
        t0 = datetime.fromisoformat(started.replace("Z", "+00:00"))
        t1 = datetime.fromisoformat(finished.replace("Z", "+00:00"))
        return round((t1 - t0).total_seconds(), 2)
    except ValueError:
        return None


def _as_int(value: Any) -> int | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    return None


def _as_float(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _read_cost(value: Any) -> float | None:
    amount = _as_float(value)
    if amount is not None and math.isfinite(amount) and amount >= 0:
        return amount
    return None


def _apply_rewards_dict(summary: TrialSummary, rewards: dict[str, Any]) -> None:
    if summary.reward is None and "reward" in rewards:
        summary.reward = _as_float(rewards.get("reward"))
    if summary.cycles is None and "cycles" in rewards:
        summary.cycles = _as_int(rewards.get("cycles"))
    if summary.speedup is None and "speedup" in rewards:
        summary.speedup = _as_float(rewards.get("speedup"))
    if summary.tamper_free is None and "tamper_free" in rewards:
        summary.tamper_free = _as_int(rewards.get("tamper_free"))


def _extract_token_breakdown(data: dict[str, Any]) -> tuple[int | None, int | None, int | None]:
    agent_res = data.get("agent_result") or {}
    if not isinstance(agent_res, dict):
        return (None, None, None)
    return (
        _as_int(agent_res.get("n_input_tokens")),
        _as_int(agent_res.get("n_output_tokens")),
        _as_int(agent_res.get("n_cache_tokens")),
    )


def _tool_call_reads_forge_skill(fn_name: str, args: Any) -> bool:
    name = (fn_name or "").lower()
    raw = json.dumps(args, ensure_ascii=False).lower() if not isinstance(args, str) else args.lower()
    if "forge/skill.md" not in raw and "forge\\\\skill.md" not in raw:
        return False
    if any(tok in name for tok in ("read", "view", "open", "cat", "file")):
        return True
    if any(tok in name for tok in ("command", "shell", "bash", "exec", "run")):
        return any(cmd in raw for cmd in ("cat ", "sed ", "head ", "tail ", "less ", "bat ", "python"))
    return True


def _parse_trajectory(
    path: Path,
) -> tuple[int, bool, tuple[int | None, int | None, int | None], float | None] | None:
    if not path.is_file():
        return None
    try:
        traj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(traj, dict):
        return None
    tool_count = 0
    skill_read = False
    for step in traj.get("steps") or []:
        if not isinstance(step, dict) or step.get("source") != "agent":
            continue
        for call in step.get("tool_calls") or []:
            if not isinstance(call, dict):
                continue
            tool_count += 1
            if not skill_read and _tool_call_reads_forge_skill(
                str(call.get("function_name") or ""),
                call.get("arguments"),
            ):
                skill_read = True
    fm = traj.get("final_metrics") or {}
    tokens = (
        _as_int(fm.get("total_prompt_tokens")),
        _as_int(fm.get("total_completion_tokens")),
        _as_int(fm.get("total_cached_tokens")),
    )
    return tool_count, skill_read, tokens, _read_cost(fm.get("total_cost_usd"))


def _infer_task_name(trial_dir: Path, result_data: dict[str, Any]) -> str:
    tn = result_data.get("task_name")
    if isinstance(tn, str) and tn.strip():
        return tn.strip()
    name = trial_dir.name
    if "__" in name:
        return name.split("__", 1)[0]
    return name


def parse_trial(trial_dir: Path) -> TrialSummary:
    summary = TrialSummary(trial_dir=trial_dir.name)
    data: dict[str, Any] = {}
    result_path = trial_dir / "result.json"
    if result_path.is_file():
        try:
            loaded = json.loads(result_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError) as exc:
            summary.error = f"result.json error: {exc}"
        if data:
            ver = data.get("verifier_result") or {}
            if isinstance(ver, dict) and isinstance(ver.get("rewards"), dict):
                _apply_rewards_dict(summary, ver["rewards"])
            summary.duration_sec = _parse_iso_duration(data.get("started_at"), data.get("finished_at"))
            summary.input_tokens, summary.output_tokens, summary.cached_tokens = (
                _extract_token_breakdown(data)
            )
            if isinstance(data.get("reward_valid"), bool):
                summary.reward_valid = data["reward_valid"]
            exc_info = data.get("exception_info")
            if exc_info:
                summary.error = str(exc_info.get("exception_type") or exc_info)[:120]

    summary.task_name = _infer_task_name(trial_dir, data)

    reward_json_path = trial_dir / "verifier" / "reward.json"
    if reward_json_path.is_file():
        try:
            rj = json.loads(reward_json_path.read_text(encoding="utf-8"))
            if isinstance(rj, dict):
                _apply_rewards_dict(summary, rj)
        except (OSError, json.JSONDecodeError):
            pass

    if summary.reward is None:
        reward_path = trial_dir / "verifier" / "reward.txt"
        if reward_path.is_file():
            try:
                summary.reward = float(reward_path.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                pass

    summary.replay_recorded = (trial_dir / "workspace" / "history.jsonl").is_file() or any(
        trial_dir.glob("steps/*/workspace/history.jsonl")
    )
    trajectory_cost = None
    traj_info = _parse_trajectory(trial_dir / "agent" / "trajectory.json")
    if traj_info is not None:
        tool_count, skill_read, (t_inp, t_out, t_cached), trajectory_cost = traj_info
        summary.tool_calls = tool_count
        summary.skill_read = skill_read
        if summary.input_tokens is None:
            summary.input_tokens = t_inp
        if summary.output_tokens is None:
            summary.output_tokens = t_out
        if summary.cached_tokens is None:
            summary.cached_tokens = t_cached

    config = data.get("config") or {}
    agent = data.get("agent_info") or {}
    if config.get("source_trial") or agent.get("name") in {"nop", "oracle"}:
        summary.cost_usd = 0.0
        summary.cost_complete = True
    elif data.get("step_results") and data.get("agent_result") is None:
        costs = [
            _read_cost((step.get("agent_result") or {}).get("cost_usd"))
            for step in data["step_results"]
        ]
        known = [cost for cost in costs if cost is not None]
        summary.cost_usd = sum(known) if known else None
        summary.cost_complete = len(known) == len(costs)
    else:
        agent_result = data.get("agent_result")
        if isinstance(agent_result, dict):
            summary.cost_usd = _read_cost(agent_result.get("cost_usd"))
        if summary.cost_usd is None:
            summary.cost_usd = trajectory_cost
        summary.cost_complete = summary.cost_usd is not None

    ctrf_path = trial_dir / "verifier" / "ctrf.json"
    if ctrf_path.is_file():
        try:
            ctrf = json.loads(ctrf_path.read_text(encoding="utf-8"))
            tests = ((ctrf.get("results") or {}).get("tests")) or []
            summary.total_tests = len(tests)
            for t in tests:
                status = t.get("status")
                name = str(t.get("name") or "unknown")
                if status == "passed":
                    summary.passed_tests += 1
                else:
                    summary.failed_tests.append(name.split("::")[-1])
        except (OSError, json.JSONDecodeError):
            pass

    agent_log = trial_dir / "agent" / "antigravity-cli.txt"
    if agent_log.is_file():
        try:
            text = agent_log.read_text(encoding="utf-8", errors="replace").lower()
            summary.skill_mentioned = "forge" in text or "super-ralph" in text
        except OSError:
            pass

    expect_deleg = None
    for task_key, spec in TASKS.items():
        if task_key == summary.task_name or summary.task_name.endswith(f"/{task_key}"):
            if spec.get("herdr_env") == "off":
                continue
            expect_deleg = spec.get("expect_delegation")
            break
    # Override expectation if the trial directory sits under a variant folder (e.g. herdr-parallel-no-hc).
    for part in trial_dir.parts:
        if part in TASKS and TASKS[part].get("expect_delegation"):
            expect_deleg = TASKS[part]["expect_delegation"]
            break
    hm = herdr_metrics.analyze_herdr_trial(
        trial_dir,
        expect_delegation=expect_deleg,
        parent_tokens=summary.tokens,
    )
    if hm.present or (config.get("agent") or {}).get("name") == DEFAULT_HERDR_AGENT:
        summary.herdr = hm

    return summary


def _is_trial_dir(path: Path) -> bool:
    if not path.is_dir():
        return False
    if (path / "verifier").is_dir() or (path / "agent").is_dir():
        return True
    result_path = path / "result.json"
    if result_path.is_file():
        try:
            data = json.loads(result_path.read_text(encoding="utf-8"))
            return isinstance(data, dict) and "trial_name" in data
        except (OSError, json.JSONDecodeError):
            return False
    return False


def find_trial_dirs(job_dir: Path) -> list[Path]:
    if not job_dir.is_dir():
        return []
    found: list[Path] = []
    seen: set[Path] = set()

    def _walk(node: Path, depth: int) -> None:
        if depth > 3:
            return
        for child in sorted(node.iterdir()):
            if not child.is_dir():
                continue
            if _is_trial_dir(child):
                resolved = child.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(child)
            else:
                _walk(child, depth + 1)

    _walk(job_dir, 0)
    return found


def _arm_stats(trials: list[TrialSummary]) -> dict[str, Any]:
    rewards = [t.reward for t in trials if t.reward is not None]
    durations = [t.duration_sec for t in trials if t.duration_sec is not None]
    in_tok = [t.input_tokens for t in trials if t.input_tokens is not None]
    out_tok = [t.output_tokens for t in trials if t.output_tokens is not None]
    cached_tok = [t.cached_tokens for t in trials if t.cached_tokens is not None]
    tools = [t.tool_calls for t in trials if t.tool_calls is not None]
    cycles = [t.cycles for t in trials if t.cycles is not None and t.cycles > 0]
    speedups = [t.speedup for t in trials if t.speedup is not None and t.speedup > 0]
    traced = [t for t in trials if t.skill_read is not None]
    passes = sum(1 for r in rewards if r >= 1.0)
    pass_hat_k: float | None = None
    if trials and rewards:
        pass_hat_k = 1.0 if passes == len(trials) else 0.0
    return {
        "count": len(trials),
        "passes": passes,
        "scored": len(rewards),
        "pass_hat_k": pass_hat_k,
        "mean_reward": round(sum(rewards) / len(rewards), 3) if rewards else None,
        "mean_sec": round(sum(durations) / len(durations), 2) if durations else None,
        "mean_in": round(sum(in_tok) / len(in_tok), 0) if in_tok else None,
        "mean_out": round(sum(out_tok) / len(out_tok), 0) if out_tok else None,
        "mean_cached": round(sum(cached_tok) / len(cached_tok), 0) if cached_tok else None,
        "mean_tools": round(sum(tools) / len(tools), 1) if tools else None,
        "mean_cycles": round(sum(cycles) / len(cycles), 1) if cycles else None,
        "mean_speedup": round(sum(speedups) / len(speedups), 2) if speedups else None,
        "skill_read_hits": sum(1 for t in traced if t.skill_read),
        "traced_count": len(traced),
        "skill_hits": sum(1 for t in trials if t.skill_mentioned),
    }


def _fmt_int(value: float | int | None) -> str:
    return "-" if value is None else str(int(round(value)))


def _fmt_cost(value: float | None) -> str:
    return "unknown" if value is None else f"${value:.6g}"


def _cost_row(arm: str, paths: list[Path], trials: list[TrialSummary]) -> str:
    jobs: dict[Path, list[TrialSummary]] = {}
    for path, trial in zip(paths, trials):
        jobs.setdefault(path.parent, []).append(trial)

    subtotals = []
    retries = 0
    missing_trials = 0
    for job, job_trials in jobs.items():
        costs = [trial.cost_usd for trial in job_trials if trial.cost_usd is not None]
        subtotal = sum(costs) if costs else None
        try:
            result = json.loads((job / "result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            result = {}
        if not isinstance(result, dict):
            result = {}
        stats = result.get("stats")
        if not isinstance(stats, dict):
            stats = {}
        job_retries = _as_int(stats.get("n_retries")) or 0
        retries += job_retries
        expected = _as_int(result.get("n_total_trials")) or len(job_trials)
        missing_trials += max(0, expected - len(job_trials))
        job_cost = _read_cost(stats.get("cost_usd"))
        if job_cost is not None and (job_retries or expected > len(job_trials)):
            # Harbor keeps retry spend in job stats after deleting attempt files.
            subtotal = job_cost if subtotal is None else max(subtotal, job_cost)
        if subtotal is not None:
            subtotals.append(subtotal)

    successes = sum(
        trial.reward is not None and trial.reward >= 1.0
        and (trial.reward_valid if trial.reward_valid is not None else not trial.error)
        for trial in trials
    )
    priced = sum(trial.cost_complete for trial in trials)
    total = sum(subtotals) if subtotals else None
    complete = priced == len(trials) and not retries and not missing_trials
    per_success = _fmt_cost(total / successes) if total is not None and successes else "unknown"
    spend = _fmt_cost(total)
    if total is not None and not complete:
        spend += " (partial)"
        if successes:
            per_success = f"≥{per_success}"
    return (
        f"| {arm} | {spend} | {priced}/{len(trials) + missing_trials} | {retries} | "
        f"{successes} | {per_success if successes else '-'} |"
    )


def _forge_gate(trial: TrialSummary, arm: str) -> str:
    if arm != "forge":
        return "-"
    if trial.error or trial.reward is None:
        return "ERROR"
    if trial.skill_read is None:
        return "NO_TRACE"
    if not trial.skill_read:
        return "UNTRIGGERED"
    if trial.cycles is not None:
        passed = trial.reward > 0.0 and trial.tamper_free != 0
    else:
        passed = trial.reward >= 1.0
    return "PASS" if passed else "FAIL"


def _forge_gate_summary(trials: list[TrialSummary], arm: str) -> str:
    if arm != "forge" or not trials:
        return "-"
    gates = [_forge_gate(t, arm) for t in trials]
    passed = sum(1 for g in gates if g == "PASS")
    untriggered = sum(1 for g in gates if g == "UNTRIGGERED")
    if untriggered > 0:
        return f"{passed}/{len(trials)} ({untriggered} untriggered)"
    return f"{passed}/{len(trials)}"


def _herdr_arm_row(arm: str, trials: list[TrialSummary]) -> str:
    ht = [t.herdr for t in trials if t.herdr is not None]
    if not ht:
        return f"| {arm} | 0 | - | - | - | - | - | - | - | - |"
    pos_expected = [h for h in ht if h.expect_delegation in {"parallel", "any"}]
    tp = sum(1 for h in pos_expected if h.delegated)
    neg_expected = [h for h in ht if h.expect_delegation in {"none", "unavailable"}]
    fp = sum(1 for h in neg_expected if h.child_spawns or h.blocked_spawns)
    prec = f"{tp}/{tp + fp}" if (tp + fp) else "-"
    rec = f"{tp}/{len(pos_expected)}" if pos_expected else "-"
    overlaps = [h.parallel_overlap_sec for h in ht if h.delegated]
    mean_ov = f"{sum(overlaps) / len(overlaps):.1f}s" if overlaps else "-"
    ver = [h for h in ht if h.child_verified is not None]
    ver_s = f"{sum(1 for h in ver if h.child_verified)}/{len(ver)}" if ver else "-"
    cln = [h for h in ht if h.cleanup_ok is not None]
    cln_s = f"{sum(1 for h in cln if h.cleanup_ok)}/{len(cln)}" if cln else "-"
    fakes = sum(1 for h in ht if not h.no_fake_delegation)
    toks = [h.total_tokens_all_agents for h in ht if h.total_tokens_all_agents is not None]
    mean_tok = _fmt_int(sum(toks) / len(toks)) if toks else "-"
    gates = [t.herdr_gate for t in trials if t.herdr_gate is not None]
    gate_s = f"{sum(gates)}/{len(gates)}" if gates else "-"
    return f"| {arm} | {len(ht)} | {prec} | {rec} | {mean_ov} | {ver_s} | {cln_s} | {fakes} | {mean_tok} | {gate_s} |"


def render_summary(
    raw_dir: Path,
    forge_dir: Path,
    task_label: str | None = None,
    baseline_label: str = "raw",
    treatment_label: str = "forge",
) -> str:
    raw_paths = find_trial_dirs(raw_dir)
    forge_paths = find_trial_dirs(forge_dir)
    raw_trials = [parse_trial(d) for d in raw_paths]
    forge_trials = [parse_trial(d) for d in forge_paths]
    raw_st = _arm_stats(raw_trials)
    forge_st = _arm_stats(forge_trials)
    all_trials = raw_trials + forge_trials
    has_cycles = any(t.cycles is not None for t in all_trials)
    has_herdr = any(t.herdr is not None for t in all_trials)
    distinct_tasks = sorted({t.task_name for t in all_trials if t.task_name})
    header_task = task_label or (
        ", ".join(distinct_tasks) if distinct_tasks else "software-factory/csv-report-fix"
    )

    lines = [
        "# Software Factory A/B Eval Summary",
        "",
        f"- Task(s): `{header_task}`",
        f"- {baseline_label} job dir: `{raw_dir}`",
        f"- {treatment_label} job dir: `{forge_dir}`",
        f"- Generated: `{datetime.now(timezone.utc).isoformat(timespec='seconds')}`",
        "",
        "## Arm Comparison",
        "",
    ]
    if has_cycles:
        lines.append(
            "| Arm | Trials | Passed | pass^k | Mean Reward | Mean Cycles | Mean Speedup | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |"
        )
        lines.append(
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"
        )
    else:
        lines.append(
            "| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |"
        )
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")

    for label, st, arm_trials in [(baseline_label, raw_st, raw_trials), (treatment_label, forge_st, forge_trials)]:
        pk = "-" if st["pass_hat_k"] is None else f"{st['pass_hat_k']:.1f}"
        mr = "-" if st["mean_reward"] is None else f"{st['mean_reward']:.3f}"
        ms = "-" if st["mean_sec"] is None else f"{st['mean_sec']:.2f}"
        tok = (
            "-"
            if st["mean_in"] is None and st["mean_out"] is None
            else f"{_fmt_int(st['mean_in'])}/{_fmt_int(st['mean_out'])}/{_fmt_int(st['mean_cached'])}"
        )
        mtools = "-" if st["mean_tools"] is None else f"{st['mean_tools']:.1f}"
        sread = f"{st['skill_read_hits']}/{st['traced_count']}" if st["traced_count"] else "-"
        fgate = _forge_gate_summary(arm_trials, "forge" if label == treatment_label else "raw")
        if has_cycles:
            mc = "-" if st["mean_cycles"] is None else _fmt_int(st["mean_cycles"])
            msp = "-" if st["mean_speedup"] is None else f"{st['mean_speedup']:.2f}x"
            lines.append(
                f"| {label} | {st['count']} | {st['passes']}/{st['scored']} | {pk} | {mr} | {mc} | {msp} | {ms} | {tok} | {mtools} | {sread} | {fgate} |"
            )
        else:
            lines.append(
                f"| {label} | {st['count']} | {st['passes']}/{st['scored']} | {pk} | {mr} | {ms} | {tok} | {mtools} | {sread} | {fgate} |"
            )

    lines.extend([
        "", "## Model Cost", "",
        "| Arm | Known Model USD | Final Trials With Cost | Retries | Verified Successes | USD per Success |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        _cost_row(baseline_label, raw_paths, raw_trials),
        _cost_row(treatment_label, forge_paths, forge_trials),
        "", "Verified successes have valid rewards of at least 1.0. "
        "Partial totals include recorded spend. The cost per verified success is then a lower bound.",
    ])

    if has_herdr:
        lines.extend([
            "", "## Herdr Multi-Agent Metrics", "",
            "| Arm | Herdr Trials | Trigger Precision | Trigger Recall | Mean Overlap | Verified | Cleanup | Fake Claims | Mean Total Tok (All) | Herdr Gate |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            _herdr_arm_row(baseline_label, raw_trials),
            _herdr_arm_row(treatment_label, forge_trials),
            "",
            "The Herdr Gate requires full task reward and audit evidence for the expected workflow.",
            "",
            "| Arm | Trial | Expect | Env Active | Delegated | Spawns (int/print/blk) | Overlap | Verified | Cleanup | Fake Claim | Child Sessions | Total Tok (All) | Appropriate | Unavailable Reported | Herdr Gate |",
            "| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |",
        ])
        for label, trials in [(baseline_label, raw_trials), (treatment_label, forge_trials)]:
            for t in trials:
                h = t.herdr
                if h is None:
                    continue
                exp = h.expect_delegation or "-"
                env_a = "yes" if h.herdr_env_active else "no"
                del_s = "yes" if h.delegated else "no"
                spw = f"{h.interactive_spawns}/{h.print_only_spawns}/{h.blocked_spawns}"
                ov = f"{h.parallel_overlap_sec:.1f}s"
                ver_s = "-" if h.child_verified is None else ("yes" if h.child_verified else "no")
                cln_s = "-" if h.cleanup_ok is None else ("yes" if h.cleanup_ok else "no")
                fake_s = "no" if h.no_fake_delegation else "YES"
                tot_tok = _fmt_int(h.total_tokens_all_agents)
                if not h.child_tokens_complete and h.total_tokens_all_agents is not None:
                    tot_tok += "*"
                app_s = "-" if h.delegation_appropriate is None else ("yes" if h.delegation_appropriate else "no")
                unav_s = ("yes" if h.unavailable_reported else "no") if exp == "unavailable" else "-"
                gate = "-" if t.herdr_gate is None else ("PASS" if t.herdr_gate else "FAIL")
                lines.append(
                    f"| {label} | `{t.trial_dir}` | {exp} | {env_a} | {del_s} | {spw} | {ov} | {ver_s} | {cln_s} | {fake_s} | {h.child_sessions_count} | {tot_tok} | {app_s} | {unav_s} | {gate} |"
                )

    lines.extend(["", "## Per-Trial Details", ""])
    if has_cycles:
        lines.append(
            "| Arm | Task | Trial | Reward | Cycles | Speedup | Tamper Free | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error | Model USD | Replay |"
        )
        lines.append(
            "| --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- | --- | --- | ---: | --- |"
        )
    else:
        lines.append(
            "| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error | Model USD | Replay |"
        )
        lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | ---: | --- |")

    for label, trials in [(baseline_label, raw_trials), (treatment_label, forge_trials)]:
        for t in trials:
            rw = "-" if t.reward is None else (f"{t.reward:.3f}" if has_cycles else f"{t.reward:.1f}")
            tests = f"{t.passed_tests}/{t.total_tests}" if t.total_tests else "-"
            sec = "-" if t.duration_sec is None else f"{t.duration_sec:.2f}"
            tok = (
                "-"
                if t.input_tokens is None and t.output_tokens is None
                else f"{_fmt_int(t.input_tokens)}/{_fmt_int(t.output_tokens)}/{_fmt_int(t.cached_tokens)}"
            )
            tools = "-" if t.tool_calls is None else str(t.tool_calls)
            sread = "-" if t.skill_read is None else ("yes" if t.skill_read else "no")
            fgate = _forge_gate(t, "forge" if label == treatment_label else "raw")
            note = ", ".join(t.failed_tests) if t.failed_tests else (t.error or "none")
            cost = _fmt_cost(t.cost_usd)
            if t.cost_usd is not None and not t.cost_complete:
                cost += " (partial)"
            replay = "recorded" if t.replay_recorded else "-"
            if has_cycles:
                cyc = "-" if t.cycles is None or t.cycles <= 0 else str(t.cycles)
                spd = "-" if t.speedup is None or t.speedup <= 0 else f"{t.speedup:.2f}x"
                tf = "-" if t.tamper_free is None else ("yes" if t.tamper_free == 1 else "no")
                lines.append(
                    f"| {label} | `{t.task_name}` | `{t.trial_dir}` | {rw} | {cyc} | {spd} | {tf} | {tests} | {sec} | {tok} | {tools} | {sread} | {fgate} | {note} | {cost} | {replay} |"
                )
            else:
                lines.append(
                    f"| {label} | `{t.trial_dir}` | {rw} | {tests} | {sec} | {tok} | {tools} | {sread} | {fgate} | {note} | {cost} | {replay} |"
                )
    lines.append("")
    return "\n".join(lines)


def run_controls(jobs_dir: Path, tasks: list[str]) -> int:
    for task_key in tasks:
        spec = TASKS[task_key]
        src_args = _task_harbor_args(task_key)
        if spec["kind"] == "local":
            nop_dir = jobs_dir / f"ctrl-{task_key}-nop"
            rc_nop = _run_harbor(
                ["harbor", "run", *src_args, "-a", "nop", "--jobs-dir", str(nop_dir), "--job-name", "run"]
            )
            if rc_nop != 0:
                print(f"{task_key} nop exited {rc_nop}", file=sys.stderr)
                return rc_nop
            nop_trials = [parse_trial(d) for d in find_trial_dirs(nop_dir)]
            nop_rewards = [t.reward for t in nop_trials]
            print(f"{task_key} nop rewards: {nop_rewards}", flush=True)
            expected = spec["nop_expected"]
            if not nop_rewards or any(r != expected for r in nop_rewards):
                print(f"FAIL: {task_key} expected nop reward == {expected}", file=sys.stderr)
                return 1

        ora_dir = jobs_dir / f"ctrl-{task_key}-oracle"
        rc_ora = _run_harbor(
            ["harbor", "run", *src_args, "-a", "oracle", "--jobs-dir", str(ora_dir), "--job-name", "run"]
        )
        if rc_ora != 0:
            print(f"{task_key} oracle exited {rc_ora}", file=sys.stderr)
            return rc_ora
        ora_trials = [parse_trial(d) for d in find_trial_dirs(ora_dir)]
        ora_rewards = [t.reward for t in ora_trials]
        print(f"{task_key} oracle rewards: {ora_rewards}", flush=True)
        oracle_min = spec["oracle_min"]
        if not ora_rewards or any(r is None or r < oracle_min for r in ora_rewards):
            print(f"FAIL: {task_key} expected oracle reward >= {oracle_min}", file=sys.stderr)
            return 1
    return 0


def _infer_quota_target(agent: str, model: str) -> tuple[str | None, str | None]:
    agent_low = (agent or "").lower()
    model_low = (model or "").lower()
    if "antigravity" in agent_low or "agy" in agent_low:
        pool = "claude-gpt" if ("claude" in model_low or "gpt" in model_low) else "gemini"
        return "agy", pool
    if "codex" in agent_low:
        return "codex", None
    if "claude" in agent_low:
        return "claude", None
    if "pi" in agent_low:
        return "pi", None
    return None, None


def _check_quota_preflight(agent: str, model: str) -> int:
    import shutil

    quota_bin = shutil.which("agent-quota")
    runner, pool = _infer_quota_target(agent, model)
    if not quota_bin or not runner:
        return 0
    cmd = [quota_bin, "--require", runner, "--cache-sec", "60"]
    if pool:
        cmd.extend(["--pool", pool])
    rc = subprocess.run(cmd, cwd=ROOT).returncode
    if rc == 1:
        print(
            f"Aborted: {runner}/{pool or 'default'} quota is below threshold. Pass --skip-quota to override.",
            file=sys.stderr,
        )
        return 1
    return 0


def _harbor_supports_flag(flag: str) -> bool:
    try:
        proc = subprocess.run(
            ["harbor", "run", "--help"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        return flag in ((proc.stdout or "") + (proc.stderr or ""))
    except (OSError, subprocess.SubprocessError):
        return False


def run_ab(
    jobs_dir: Path,
    k: int,
    model: str,
    only: str | None = None,
    agent: str = DEFAULT_AGENT,
    out: Path = ROOT / "results" / "ab-summary.md",
    tasks: list[str] | None = None,
    record: bool = False,
    skip_quota: bool = False,
    herdr_env: str = "off",
    arm_skills: list[Path] | None = None,
    baseline_label: str = "raw",
    treatment_label: str = "forge",
) -> int:
    effective_agent = (
        DEFAULT_HERDR_AGENT
        if (herdr_env == "on" and agent == DEFAULT_AGENT)
        else agent
    )
    if not skip_quota:
        rc_quota = _check_quota_preflight(effective_agent, model)
        if rc_quota != 0:
            return rc_quota
    selected = tasks or ["csv-report-fix"]
    ts = time.strftime("%Y%m%d-%H%M%S")
    existing_pp = os.environ.get("PYTHONPATH", "")
    base_env = {
        "AGY_FORCE_AUTH_JSON": "1",
        "PYTHONPATH": f"{ROOT}{os.pathsep}{existing_pp}" if existing_pp else str(ROOT),
    }
    skills = resolve_skills(arm_skills) if only != "raw" else []
    supports_skip_creds = _harbor_supports_flag("--skip-credential-checks")
    raw_root = jobs_dir / f"{baseline_label}-{ts}"
    forge_root = jobs_dir / f"{treatment_label}-{ts}"

    for task_key in selected:
        spec = TASKS[task_key]
        src_args = _task_harbor_args(task_key)
        needs_task_folder = len(selected) > 1 or spec.get("herdr_env") == "off"
        raw_dir = raw_root / task_key if needs_task_folder else raw_root
        forge_dir = forge_root / task_key if needs_task_folder else forge_root
        task_env = dict(base_env)
        task_env["HERDR_ENV"] = str(spec.get("herdr_env") or herdr_env)

        for arm, arm_label, job_dir in (
            ("raw", baseline_label, raw_dir),
            ("forge", treatment_label, forge_dir),
        ):
            if only is not None and arm != only:
                continue
            cmd = [
                "harbor", "run",
                *src_args,
                "-a", effective_agent,
                "-m", model,
                "-k", str(k),
                "-n", "1",
                "--jobs-dir", str(job_dir),
                "--job-name", "run",
            ]
            if supports_skip_creds:
                cmd.append("--skip-credential-checks")
            if record:
                cmd.append("--record")
            if arm == "forge":
                for skill in skills:
                    cmd.extend(["--skill", str(skill)])
            rc = _run_harbor(cmd, extra_env=task_env)
            if rc != 0:
                return rc

    if only is None:
        out.parent.mkdir(parents=True, exist_ok=True)
        report = render_summary(
            raw_root,
            forge_root,
            task_label=", ".join(selected),
            baseline_label=baseline_label,
            treatment_label=treatment_label,
        )
        out.write_text(report, encoding="utf-8")
        print(report)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Harbor software-factory A/B eval runner")
    parser.add_argument("--controls", action="store_true", help="Run nop and oracle control checks")
    parser.add_argument("--ab", action="store_true", help="Run paired raw vs forge A/B trials")
    parser.add_argument(
        "--task",
        action="append",
        dest="tasks",
        help=f"Task key to run (repeatable: {', '.join(TASKS)}, all; default: csv-report-fix)",
    )
    parser.add_argument("--only", choices=["raw", "forge"], default=None)
    parser.add_argument("--record", action="store_true", help="Record workspace changes for A/B replay")
    parser.add_argument("--skip-quota", action="store_true", help="Skip agent-quota pre-flight check before --ab")
    parser.add_argument("--herdr-env", choices=["off", "on"], default="off", help="Wrap top-level agy in headless hc with audit shim")
    parser.add_argument("--arm-skills", action="append", type=Path, dest="arm_skills", help="Override treatment arm skill dir (repeatable)")
    parser.add_argument("--baseline-label", default="raw", help="Label for baseline arm (default: raw)")
    parser.add_argument("--treatment-label", default="forge", help="Label for treatment arm (default: forge)")
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--agent", default=DEFAULT_AGENT)
    parser.add_argument("--jobs-dir", type=Path, default=DEFAULT_JOBS_DIR)
    parser.add_argument("--summarize", nargs=2, metavar=("RAW_JOB_DIR", "FORGE_JOB_DIR"))
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "ab-summary.md")
    args = parser.parse_args(argv)
    if args.record and not args.ab:
        parser.error("--record requires --ab")

    tasks = _expand_tasks(args.tasks)

    if args.controls:
        return run_controls(args.jobs_dir, tasks=tasks)
    if args.ab:
        return run_ab(
            args.jobs_dir,
            k=args.k,
            model=args.model,
            only=args.only,
            agent=args.agent,
            out=args.out,
            tasks=tasks,
            record=args.record,
            skip_quota=args.skip_quota,
            herdr_env=args.herdr_env,
            arm_skills=args.arm_skills,
            baseline_label=args.baseline_label,
            treatment_label=args.treatment_label,
        )
    if args.summarize:
        raw_dir, forge_dir = Path(args.summarize[0]), Path(args.summarize[1])
        report = render_summary(
            raw_dir,
            forge_dir,
            baseline_label=args.baseline_label,
            treatment_label=args.treatment_label,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
        print(report)
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
