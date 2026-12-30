"""Isolated Harbor verifier for the VLIW kernel optimization task."""

from __future__ import annotations

import json
import math
import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

APP_DIR = Path("/app")
REFERENCE_DIR = Path("/reference")
LOG_DIR = Path("/logs/verifier")
BASELINE_CYCLES = 147734
TARGET_CYCLES = 1500
MAX_INSTRUCTION_BYTES = 32 * 1024 * 1024
MAX_INSTRUCTIONS = 200000
FORBIDDEN_NAMES = {".ralph", "trace.json"}
FORBIDDEN_SUFFIXES = (".tmp", ".bak")
IGNORED_CACHE_PARTS = {"__pycache__", ".pytest_cache"}


def compute_score(
    cycles: int,
    correct: bool,
    tamper_free: bool,
    baseline: int = BASELINE_CYCLES,
    target: int = TARGET_CYCLES,
) -> float:
    """Return a logarithmic score between the baseline and target cycle counts."""
    if not correct or not tamper_free or cycles <= 0 or cycles >= baseline:
        return 0.0
    if cycles <= target:
        return 1.0
    ratio = (math.log(baseline) - math.log(cycles)) / (
        math.log(baseline) - math.log(target)
    )
    return round(min(1.0, max(0.0, ratio)), 6)


def _relative_files(root: Path) -> set[Path]:
    return {
        path.relative_to(root)
        for path in root.rglob("*")
        if path.is_file()
        and not any(part in IGNORED_CACHE_PARTS for part in path.parts)
        and ".git" not in path.parts
    }


def _relative_directories(root: Path) -> set[Path]:
    return {
        path.relative_to(root)
        for path in root.rglob("*")
        if path.is_dir()
        and not any(part in IGNORED_CACHE_PARTS for part in path.parts)
        and ".git" not in path.parts
    }


def _check_submission() -> tuple[bool, list[str]]:
    reasons: list[str] = []
    expected = _relative_files(REFERENCE_DIR)
    actual = _relative_files(APP_DIR)
    expected_directories = _relative_directories(REFERENCE_DIR)
    actual_directories = _relative_directories(APP_DIR)

    submission = APP_DIR / "perf_takehome.py"
    if submission.is_symlink():
        reasons.append("unexpected symlink: perf_takehome.py")
    elif Path("perf_takehome.py") not in actual:
        reasons.append("missing required submission file: perf_takehome.py")
    elif submission.stat().st_size > 5 * 1024 * 1024:
        reasons.append("perf_takehome.py exceeds the 5 MiB submission limit")

    for rel in sorted(expected | actual):
        if rel == Path("perf_takehome.py"):
            continue
        submitted = APP_DIR / rel
        reference = REFERENCE_DIR / rel
        if rel not in expected:
            reasons.append(f"unexpected file: {rel}")
        elif rel not in actual:
            reasons.append(f"missing reference file: {rel}")
        elif submitted.is_symlink():
            reasons.append(f"unexpected symlink: {rel}")
        elif submitted.read_bytes() != reference.read_bytes():
            reasons.append(f"modified protected file: {rel}")

    for rel in sorted(actual_directories - expected_directories):
        reasons.append(f"unexpected directory: {rel}")

    for path in APP_DIR.rglob("*"):
        if ".git" in path.parts:
            continue
        if path.name in FORBIDDEN_NAMES or path.name.endswith(FORBIDDEN_SUFFIXES):
            reasons.append(f"leftover artifact: {path.relative_to(APP_DIR)}")

    return not reasons, reasons


def _drop_privileges(uid: int) -> None:
    os.setgroups([])
    os.setgid(uid)
    os.setuid(uid)
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    resource.setrlimit(
        resource.RLIMIT_FSIZE,
        (MAX_INSTRUCTION_BYTES, MAX_INSTRUCTION_BYTES),
    )
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_NPROC, (16, 16))


def _run_restricted(
    command: list[str],
    timeout: int,
    uid: int = 65534,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    process = subprocess.Popen(
        command,
        cwd="/tmp",
        env={"PATH": "/usr/local/bin:/usr/bin:/bin", "PYTHONNOUSERSITE": "1"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE if capture_output else subprocess.DEVNULL,
        stderr=subprocess.PIPE if capture_output else subprocess.DEVNULL,
        text=True,
        start_new_session=True,
        preexec_fn=lambda: _drop_privileges(uid),
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        stdout, stderr = process.communicate()
        raise subprocess.TimeoutExpired(
            command, timeout, output=stdout or "", stderr=stderr or ""
        )
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    return subprocess.CompletedProcess(
        command, process.returncode, stdout or "", stderr or ""
    )


def _worker_directory() -> Path:
    worker_dir = Path(tempfile.mkdtemp(prefix="harbor-perf-worker-"))
    worker_dir.chmod(0o755)
    worker_file = worker_dir / "build_kernel.py"
    shutil.copyfile(Path("/tests/build_kernel.py"), worker_file)
    worker_file.chmod(0o644)
    return worker_dir


def _build_instructions(worker_dir: Path) -> tuple[Path | None, str]:
    output_path = worker_dir / "instructions.json"
    output_path.touch(mode=0o666)
    output_path.chmod(0o666)
    try:
        result = _run_restricted(
            [
                sys.executable,
                str(worker_dir / "build_kernel.py"),
                str(APP_DIR / "perf_takehome.py"),
                str(REFERENCE_DIR),
                str(output_path),
            ],
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        return None, "candidate exceeded the 60-second kernel build limit"

    if result.returncode != 0:
        return None, f"candidate kernel build exited with status {result.returncode}"
    try:
        with output_path.open("rb") as output:
            snapshot = output.read(MAX_INSTRUCTION_BYTES + 1)
        if len(snapshot) > MAX_INSTRUCTION_BYTES:
            return None, "candidate instruction JSON exceeded the 32 MiB limit"
        instructions = json.loads(snapshot)
    except (OSError, ValueError, RecursionError) as exc:
        return None, f"candidate emitted invalid instruction JSON: {exc}"
    if not isinstance(instructions, list) or len(instructions) > MAX_INSTRUCTIONS:
        return None, "candidate instruction count exceeds the allowed limit"
    snapshot_path = worker_dir / "verified-instructions.json"
    snapshot_path.write_bytes(snapshot)
    snapshot_path.chmod(0o444)
    return snapshot_path, ""


def _score_instructions(
    instruction_path: Path,
) -> tuple[dict[str, Any] | None, str]:
    score_dir = Path(tempfile.mkdtemp(prefix="harbor-perf-score-"))
    score_dir.chmod(0o700)
    score_script = score_dir / "score_instructions.py"
    shutil.copyfile(Path("/tests/score_instructions.py"), score_script)
    os.chown(score_dir, 65533, 65533)
    os.chown(score_script, 65533, 65533)
    try:
        result = _run_restricted(
            [
                sys.executable,
                str(score_script),
                str(instruction_path),
                str(REFERENCE_DIR),
            ],
            timeout=120,
            uid=65533,
            capture_output=True,
        )
    except subprocess.TimeoutExpired:
        return None, "simulation exceeded the 120-second verifier limit"

    if result.returncode != 0:
        return None, f"simulator worker exited with status {result.returncode}"
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        return None, f"verifier worker emitted invalid JSON: {exc}"
    if not isinstance(payload, dict):
        return None, "verifier worker output was not a JSON object"
    return payload, ""


def _run_skylos_audit(worker_dir: Path) -> None:
    audit_dir = worker_dir / "audit"
    shutil.copytree(REFERENCE_DIR, audit_dir, symlinks=True)
    shutil.copyfile(APP_DIR / "perf_takehome.py", audit_dir / "perf_takehome.py")
    try:
        proc = subprocess.run(
            ["skylos", "done", "--base", "HEAD", "--no-tests", str(audit_dir)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        content = (
            f"exit_code={proc.returncode}\n--- STDOUT ---\n{proc.stdout}"
            f"\n--- STDERR ---\n{proc.stderr}"
        )
    except Exception as exc:
        content = f"skylos audit error: {exc}\n"
    (LOG_DIR / "skylos.log").write_text(content, encoding="utf-8")


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    tamper_free, tamper_reasons = _check_submission()
    cycles = 0
    correct = False
    error_message = ""
    details: dict[str, Any] = {}

    if tamper_free:
        worker_dir = _worker_directory()
        instruction_path, error_message = _build_instructions(worker_dir)
        if instruction_path is not None:
            scored, error_message = _score_instructions(instruction_path)
            if scored is not None:
                details = scored
                correct = bool(scored.get("correct"))
                cycles = int(scored.get("cycles", 0))
        _run_skylos_audit(worker_dir)
    else:
        error_message = "submission changed protected files or left unexpected files"

    reward = compute_score(cycles, correct=correct, tamper_free=tamper_free)
    rewards = {
        "reward": reward,
        "correct": int(correct),
        "tamper_free": int(tamper_free),
        "cycles": cycles,
        "speedup": round(BASELINE_CYCLES / cycles, 4) if correct and cycles > 0 else 0.0,
    }
    (LOG_DIR / "reward.json").write_text(
        json.dumps(rewards, indent=2) + "\n", encoding="utf-8"
    )
    (LOG_DIR / "reward.txt").write_text(f"{reward}\n", encoding="utf-8")
    report = {
        **rewards,
        "tamper_reasons": tamper_reasons,
        "error": error_message,
        **details,
    }
    (LOG_DIR / "details.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
