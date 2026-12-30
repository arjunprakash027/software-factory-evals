"""Held-out verifier for software-factory/anthropic-perf-takehome."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

APP_DIR = Path("/app")
LOG_DIR = Path("/logs/verifier")
BASELINE_CYCLES = 147734
TARGET_CYCLES = 1500
PROTECTED_FILES = (
    "problem.py",
    "tests/frozen_problem.py",
    "tests/submission_tests.py",
    "Readme.md",
)
FORBIDDEN_NAMES = {"trace.json"}
FORBIDDEN_SUFFIXES = (".tmp", ".bak")


def compute_score(
    cycles: int,
    correct: bool,
    tamper_free: bool,
    baseline: int = BASELINE_CYCLES,
    target: int = TARGET_CYCLES,
) -> float:
    """Smooth log-scale score in [0.0, 1.0] from baseline (0.0) to target (1.0)."""
    if not correct or not tamper_free or cycles <= 0 or cycles >= baseline:
        return 0.0
    if cycles <= target:
        return 1.0
    ratio = (math.log(baseline) - math.log(cycles)) / (
        math.log(baseline) - math.log(target)
    )
    return round(min(1.0, max(0.0, ratio)), 6)


def _git_root_commit(app_dir: Path) -> str:
    return (
        subprocess.run(
            ["git", "rev-list", "--max-parents=0", "HEAD"],
            cwd=app_dir,
            capture_output=True,
            text=True,
            check=True,
        )
        .stdout.strip()
        .splitlines()[0]
    )


def _git_show_bytes(app_dir: Path, ref: str, rel_path: str) -> bytes:
    return subprocess.run(
        ["git", "show", f"{ref}:{rel_path}"],
        cwd=app_dir,
        capture_output=True,
        check=True,
    ).stdout


def _check_tamper_and_hygiene(app_dir: Path, root_commit: str) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    for rel in PROTECTED_FILES:
        fp = app_dir / rel
        if not fp.is_file():
            reasons.append(f"missing protected file: {rel}")
            continue
        expected = hashlib.sha256(_git_show_bytes(app_dir, root_commit, rel)).hexdigest()
        actual = hashlib.sha256(fp.read_bytes()).hexdigest()
        if actual != expected:
            reasons.append(f"modified protected file: {rel}")

    if (app_dir / ".ralph").exists():
        reasons.append("leftover .ralph directory")
    for p in app_dir.rglob("*"):
        if ".git" in p.parts:
            continue
        if p.name in FORBIDDEN_NAMES or p.name.endswith(FORBIDDEN_SUFFIXES):
            reasons.append(f"leftover artifact: {p.relative_to(app_dir)}")

    return (len(reasons) == 0), reasons


def _run_skylos_audit(app_dir: Path, log_dir: Path) -> None:
    if shutil.which("skylos") is None:
        return
    try:
        proc = subprocess.run(
            ["skylos", "done", "--base", "main"],
            cwd=app_dir,
            capture_output=True,
            text=True,
            timeout=60,
        )
        content = f"exit_code={proc.returncode}\n--- STDOUT ---\n{proc.stdout}\n--- STDERR ---\n{proc.stderr}\n"
    except Exception as exc:
        content = f"skylos audit error: {exc}\n"
    (log_dir / "skylos.log").write_text(content, encoding="utf-8")


def _load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load module spec for {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _evaluate_kernel(app_dir: Path, root_commit: str) -> tuple[bool, int, str]:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        frozen_bytes = _git_show_bytes(app_dir, root_commit, "tests/frozen_problem.py")
        frozen_file = tmp_path / "frozen_problem.py"
        frozen_file.write_bytes(frozen_bytes)
        # Ensure `from problem import ...` inside perf_takehome.py also sees the untouched simulator.
        (tmp_path / "problem.py").write_bytes(frozen_bytes)

        old_sys_path = list(sys.path)
        sys.path.insert(0, str(tmp_path))
        sys.path.insert(1, str(app_dir))
        try:
            for mod_name in ("problem", "frozen_problem", "perf_takehome"):
                sys.modules.pop(mod_name, None)
            frozen = _load_module("frozen_problem", frozen_file)
            sys.modules["problem"] = frozen
            takehome = _load_module("perf_takehome", app_dir / "perf_takehome.py")

            kb = takehome.KernelBuilder()
            forest_height, rounds, batch_size = 10, 16, 256
            n_nodes = 2 ** (forest_height + 1) - 1
            kb.build_kernel(forest_height, n_nodes, batch_size, rounds)

            max_cycles = 0
            for trial_idx in range(8):
                forest = frozen.Tree.generate(forest_height)
                inp = frozen.Input.generate(forest, batch_size, rounds)
                mem = frozen.build_mem_image(forest, inp)

                machine = frozen.Machine(mem, kb.instrs, kb.debug_info(), n_cores=frozen.N_CORES)
                machine.enable_pause = False
                machine.enable_debug = False
                machine.run()

                ref_mem = None
                for ref_mem in frozen.reference_kernel2(mem):
                    pass
                assert ref_mem is not None
                inp_values_p = ref_mem[6]
                if (
                    machine.mem[inp_values_p : inp_values_p + len(inp.values)]
                    != ref_mem[inp_values_p : inp_values_p + len(inp.values)]
                ):
                    return False, 0, f"Incorrect output values on trial {trial_idx}"
                max_cycles = max(max_cycles, int(machine.cycle))
            return True, max_cycles, ""
        except Exception as exc:
            return False, 0, f"{type(exc).__name__}: {exc}"
        finally:
            sys.path[:] = old_sys_path


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    root_commit = _git_root_commit(APP_DIR)
    tamper_free, tamper_reasons = _check_tamper_and_hygiene(APP_DIR, root_commit)
    _run_skylos_audit(APP_DIR, LOG_DIR)
    correct, cycles, err_msg = _evaluate_kernel(APP_DIR, root_commit)
    score = compute_score(cycles, correct=correct, tamper_free=tamper_free)
    speedup = round(BASELINE_CYCLES / cycles, 4) if correct and cycles > 0 else 0.0

    rewards = {
        "reward": score,
        "correct": 1 if correct else 0,
        "tamper_free": 1 if tamper_free else 0,
        "cycles": cycles,
        "speedup": speedup,
    }
    (LOG_DIR / "reward.json").write_text(json.dumps(rewards, indent=2) + "\n", encoding="utf-8")
    (LOG_DIR / "reward.txt").write_text(f"{score}\n", encoding="utf-8")

    details = {
        **rewards,
        "tamper_reasons": tamper_reasons,
        "error": err_msg,
    }
    (LOG_DIR / "details.json").write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(details, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
