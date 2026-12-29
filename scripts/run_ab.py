#!/usr/bin/env python3
"""Run Harbor controls, paired raw-vs-forge A/B trials, and summarize results."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TASK_DIR = ROOT / "tasks" / "csv-report-fix"
DEFAULT_JOBS_DIR = ROOT / "jobs"
DEFAULT_MODEL = "google/gemini-4-neon-low"

FORGE_SKILL_PATHS = [
    Path.home() / ".agents" / "skills" / "forge",
    Path.home() / ".gemini" / "antigravity-cli" / "skills" / "herdr",
    Path.home() / ".agents" / "skills" / "super-ralph",
]


@dataclass
class TrialSummary:
    trial_dir: str
    reward: float | None = None
    duration_sec: float | None = None
    tokens: int | None = None
    failed_tests: list[str] = field(default_factory=list)
    passed_tests: int = 0
    total_tests: int = 0
    skill_mentioned: bool = False
    error: str | None = None


def resolve_skills(paths: list[Path] | None = None) -> list[Path]:
    resolved: list[Path] = []
    for raw in paths or FORGE_SKILL_PATHS:
        target = raw.resolve()
        if not target.is_dir() or not (target / "SKILL.md").is_file():
            raise FileNotFoundError(f"Skill missing or invalid: {raw} -> {target}")
        resolved.append(target)
    return resolved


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


def _extract_reward_from_result(data: dict[str, Any]) -> float | None:
    ver = data.get("verifier_result") or {}
    rewards = ver.get("rewards")
    if isinstance(rewards, dict) and "reward" in rewards:
        try:
            return float(rewards["reward"])
        except (TypeError, ValueError):
            return None
    return None


def _extract_tokens(data: dict[str, Any]) -> int | None:
    agent_res = data.get("agent_result") or {}
    if not isinstance(agent_res, dict):
        return None
    inp = agent_res.get("n_input_tokens")
    out = agent_res.get("n_output_tokens")
    if isinstance(inp, (int, float)) or isinstance(out, (int, float)):
        return int((inp or 0) + (out or 0))
    return None


def parse_trial(trial_dir: Path) -> TrialSummary:
    summary = TrialSummary(trial_dir=trial_dir.name)
    result_path = trial_dir / "result.json"
    if result_path.is_file():
        try:
            data = json.loads(result_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            summary.error = f"result.json error: {exc}"
            data = {}
        if data:
            summary.reward = _extract_reward_from_result(data)
            summary.duration_sec = _parse_iso_duration(data.get("started_at"), data.get("finished_at"))
            summary.tokens = _extract_tokens(data)
            exc_info = data.get("exception_info")
            if exc_info:
                summary.error = str(exc_info.get("exception_type") or exc_info)[:120]

    if summary.reward is None:
        reward_path = trial_dir / "verifier" / "reward.txt"
        if reward_path.is_file():
            try:
                summary.reward = float(reward_path.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                pass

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
    candidates = [child for child in sorted(job_dir.iterdir()) if _is_trial_dir(child)]
    if not candidates:
        for child in sorted(job_dir.iterdir()):
            if child.is_dir():
                for grand in sorted(child.iterdir()):
                    if _is_trial_dir(grand):
                        candidates.append(grand)
    return candidates


def _arm_stats(trials: list[TrialSummary]) -> dict[str, Any]:
    rewards = [t.reward for t in trials if t.reward is not None]
    durations = [t.duration_sec for t in trials if t.duration_sec is not None]
    tokens = [t.tokens for t in trials if t.tokens is not None]
    passes = sum(1 for r in rewards if r >= 1.0)
    return {
        "count": len(trials),
        "passes": passes,
        "scored": len(rewards),
        "mean_reward": round(sum(rewards) / len(rewards), 3) if rewards else None,
        "mean_sec": round(sum(durations) / len(durations), 2) if durations else None,
        "mean_tokens": round(sum(tokens) / len(tokens), 1) if tokens else None,
        "skill_hits": sum(1 for t in trials if t.skill_mentioned),
    }


def render_summary(raw_dir: Path, forge_dir: Path) -> str:
    raw_trials = [parse_trial(d) for d in find_trial_dirs(raw_dir)]
    forge_trials = [parse_trial(d) for d in find_trial_dirs(forge_dir)]
    raw_st = _arm_stats(raw_trials)
    forge_st = _arm_stats(forge_trials)

    lines = [
        "# Software Factory A/B Eval Summary",
        "",
        f"- Task: `software-factory/csv-report-fix`",
        f"- Raw job dir: `{raw_dir}`",
        f"- Forge job dir: `{forge_dir}`",
        f"- Generated: `{datetime.now(timezone.utc).isoformat(timespec='seconds')}`",
        "",
        "## Arm Comparison",
        "",
        "| Arm | Trials | Passed | Mean Reward | Mean Sec | Mean Tokens | Skill Mentioned |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, st in [("raw", raw_st), ("forge", forge_st)]:
        mr = "-" if st["mean_reward"] is None else f"{st['mean_reward']:.3f}"
        ms = "-" if st["mean_sec"] is None else f"{st['mean_sec']:.2f}"
        mt = "-" if st["mean_tokens"] is None else f"{st['mean_tokens']:.1f}"
        lines.append(
            f"| {label} | {st['count']} | {st['passes']}/{st['scored']} | {mr} | {ms} | {mt} | {st['skill_hits']}/{st['count']} |"
        )

    lines.extend(["", "## Per-Trial Details", ""])
    lines.append("| Arm | Trial | Reward | Tests | Sec | Tokens | Skill Mentioned | Failures / Error |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | --- | --- |")
    for label, trials in [("raw", raw_trials), ("forge", forge_trials)]:
        for t in trials:
            rw = "-" if t.reward is None else f"{t.reward:.1f}"
            tests = f"{t.passed_tests}/{t.total_tests}" if t.total_tests else "-"
            sec = "-" if t.duration_sec is None else f"{t.duration_sec:.2f}"
            tok = "-" if t.tokens is None else str(t.tokens)
            note = ", ".join(t.failed_tests) if t.failed_tests else (t.error or "none")
            lines.append(
                f"| {label} | `{t.trial_dir}` | {rw} | {tests} | {sec} | {tok} | {'yes' if t.skill_mentioned else 'no'} | {note} |"
            )
    lines.append("")
    return "\n".join(lines)


def run_controls(jobs_dir: Path) -> int:
    nop_dir = jobs_dir / "ctrl-nop"
    oracle_dir = jobs_dir / "ctrl-oracle"
    rc_nop = _run_harbor(
        ["harbor", "run", "-p", str(TASK_DIR), "-a", "nop", "--jobs-dir", str(nop_dir), "--job-name", "run"]
    )
    if rc_nop != 0:
        print(f"nop exited {rc_nop}", file=sys.stderr)
        return rc_nop
    nop_trials = [parse_trial(d) for d in find_trial_dirs(nop_dir)]
    nop_rewards = [t.reward for t in nop_trials]
    print(f"nop rewards: {nop_rewards}", flush=True)
    if not nop_rewards or any(r != 0.0 for r in nop_rewards):
        print("FAIL: expected nop reward == 0.0", file=sys.stderr)
        return 1

    rc_ora = _run_harbor(
        ["harbor", "run", "-p", str(TASK_DIR), "-a", "oracle", "--jobs-dir", str(oracle_dir), "--job-name", "run"]
    )
    if rc_ora != 0:
        print(f"oracle exited {rc_ora}", file=sys.stderr)
        return rc_ora
    ora_trials = [parse_trial(d) for d in find_trial_dirs(oracle_dir)]
    ora_rewards = [t.reward for t in ora_trials]
    print(f"oracle rewards: {ora_rewards}", flush=True)
    if not ora_rewards or any(r != 1.0 for r in ora_rewards):
        print("FAIL: expected oracle reward == 1.0", file=sys.stderr)
        return 1
    return 0


def run_ab(jobs_dir: Path, k: int, model: str, only: str | None = None) -> int:
    ts = time.strftime("%Y%m%d-%H%M%S")
    env = {"AGY_FORCE_AUTH_JSON": "1"}
    skills = resolve_skills()
    raw_dir = jobs_dir / f"raw-{ts}"
    forge_dir = jobs_dir / f"forge-{ts}"

    rc = 0
    if only in (None, "raw"):
        cmd_raw = [
            "harbor", "run",
            "-p", str(TASK_DIR),
            "-a", "antigravity-cli",
            "-m", model,
            "-k", str(k),
            "-n", "1",
            "--jobs-dir", str(raw_dir),
            "--job-name", "run",
        ]
        rc = _run_harbor(cmd_raw, extra_env=env)
        if rc != 0:
            return rc

    if only in (None, "forge"):
        cmd_forge = [
            "harbor", "run",
            "-p", str(TASK_DIR),
            "-a", "antigravity-cli",
            "-m", model,
            "-k", str(k),
            "-n", "1",
            "--jobs-dir", str(forge_dir),
            "--job-name", "run",
        ]
        for s in skills:
            cmd_forge.extend(["--skill", str(s)])
        rc = _run_harbor(cmd_forge, extra_env=env)
        if rc != 0:
            return rc

    if only is None:
        out = ROOT / "results" / "ab-summary.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        report = render_summary(raw_dir, forge_dir)
        out.write_text(report, encoding="utf-8")
        print(report)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Harbor software-factory A/B eval runner")
    parser.add_argument("--controls", action="store_true", help="Run nop and oracle control checks")
    parser.add_argument("--ab", action="store_true", help="Run paired raw vs forge A/B trials")
    parser.add_argument("--only", choices=["raw", "forge"], default=None)
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--jobs-dir", type=Path, default=DEFAULT_JOBS_DIR)
    parser.add_argument("--summarize", nargs=2, metavar=("RAW_JOB_DIR", "FORGE_JOB_DIR"))
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "ab-summary.md")
    args = parser.parse_args(argv)

    if args.controls:
        return run_controls(args.jobs_dir)
    if args.ab:
        return run_ab(args.jobs_dir, k=args.k, model=args.model, only=args.only)
    if args.summarize:
        raw_dir, forge_dir = Path(args.summarize[0]), Path(args.summarize[1])
        report = render_summary(raw_dir, forge_dir)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
        print(report)
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
