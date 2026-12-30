"""Held-out black-box verifier tests for csvreport export CLI."""

from __future__ import annotations

import csv
import hashlib
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

APP_DIR = Path("/app")
CANDIDATE_UID = 65534
BASELINE_SHA256 = {
    "notes/release-checklist.txt": "15e592052e37ff2125f832b4aa96df53f84ccf29d4634b68f4d73e128946c5eb",
    "src/csvreport/__init__.py": "7e712c7d9c64df4369bed73b6f942f78ffb55020144a2a1957c9209a95e905d2",
    "tests/test_smoke.py": "014e85db7f541735268d03eb0ef303bdc49388280b83a1910674a4ab4f4ff1c2",
}
MUTABLE_FILES = {"src/csvreport/cli.py"}


@pytest.fixture
def tmp_path() -> Iterator[Path]:
    with tempfile.TemporaryDirectory(prefix="csv-case-") as directory:
        path = Path(directory)
        if os.geteuid() == 0:
            os.chown(path, CANDIDATE_UID, CANDIDATE_UID)
        yield path


def _run_candidate(args: list[str]) -> subprocess.CompletedProcess[str]:
    privileges = (
        {"user": CANDIDATE_UID, "group": CANDIDATE_UID, "extra_groups": []}
        if os.geteuid() == 0
        else {}
    )
    return subprocess.run(
        [sys.executable, *args],
        cwd=APP_DIR,
        env={
            "PATH": os.defpath,
            "PYTHONPATH": str(APP_DIR / "src"),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        capture_output=True,
        text=True,
        timeout=10,
        **privileges,
    )


def _run_export(args: list[str]) -> subprocess.CompletedProcess[str]:
    return _run_candidate(["-m", "csvreport.cli", "export", *args])


def _read_csv(path: Path) -> list[list[str]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.reader(fh))


def test_rfc4180_quoting_commas_quotes_newlines(tmp_path: Path) -> None:
    src = tmp_path / "quoted.csv"
    dst = tmp_path / "out.csv"
    input_rows = [
        ["id", "name", "note", "status"],
        ["1", "Doe, Jane", 'said "hello"', "open"],
        ["2", "O'Brien", "line1\nline2, with comma", "open"],
        ["3", "Smith, Jr.", 'skip "me"\nsecond line', "closed"],
    ]
    expected_rows = input_rows[:3]
    with src.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerows(input_rows)

    proc = _run_export(
        ["--in", str(src), "--out", str(dst), "--filter-status", "open", "--dedupe-key", "id"]
    )
    assert proc.returncode == 0, proc.stderr
    assert _read_csv(dst) == expected_rows


def test_filter_before_dedupe_preserves_order(tmp_path: Path) -> None:
    src = tmp_path / "filter_dedupe.csv"
    dst = tmp_path / "out.csv"
    rows = [
        ["id", "name", "status"],
        ["1", "first-closed", "closed"],
        ["2", "alpha-open", "open"],
        ["1", "later-open", "open"],
        ["2", "beta-open", "open"],
        ["3", "gamma-closed", "closed"],
        ["4", "delta-open", "open"],
    ]
    with src.open("w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(rows)

    proc = _run_export(
        ["--in", str(src), "--out", str(dst), "--filter-status", "open", "--dedupe-key", "id"]
    )
    assert proc.returncode == 0, proc.stderr
    assert _read_csv(dst) == [
        ["id", "name", "status"],
        ["2", "alpha-open", "open"],
        ["1", "later-open", "open"],
        ["4", "delta-open", "open"],
    ]


def test_header_only_csv_succeeds(tmp_path: Path) -> None:
    src = tmp_path / "header_only.csv"
    dst = tmp_path / "out.csv"
    src.write_text("id,name,status\n", encoding="utf-8")

    proc = _run_export(["--in", str(src), "--out", str(dst)])
    assert proc.returncode == 0, proc.stderr
    assert dst.exists()
    assert _read_csv(dst) == [["id", "name", "status"]]


def test_empty_file_fails_without_output(tmp_path: Path) -> None:
    src = tmp_path / "empty.csv"
    dst = tmp_path / "out.csv"
    src.write_text("", encoding="utf-8")

    proc = _run_export(["--in", str(src), "--out", str(dst)])
    assert proc.returncode != 0
    assert proc.stderr.strip() != ""
    assert not dst.exists()

    existing = tmp_path / "existing.csv"
    existing.write_text("keep-me\n", encoding="utf-8")
    proc2 = _run_export(["--in", str(src), "--out", str(existing)])
    assert proc2.returncode != 0
    assert proc2.stderr.strip() != ""
    assert existing.read_text(encoding="utf-8") == "keep-me\n"


def test_malformed_rows_default_mode_skips_and_warns(tmp_path: Path) -> None:
    src = tmp_path / "malformed.csv"
    dst = tmp_path / "out.csv"
    src.write_text(
        "id,name,status\n"
        "1,alice,open\n"
        "2,too-few\n"
        "3,bob,closed,extra\n"
        "4,carol,open\n",
        encoding="utf-8",
    )

    proc = _run_export(["--in", str(src), "--out", str(dst)])
    assert proc.returncode == 0, proc.stderr
    assert proc.stderr.strip() != ""
    assert _read_csv(dst) == [
        ["id", "name", "status"],
        ["1", "alice", "open"],
        ["4", "carol", "open"],
    ]


def test_malformed_rows_strict_preserves_existing_and_absent_output(tmp_path: Path) -> None:
    src = tmp_path / "malformed.csv"
    src.write_text(
        "id,name,status\n"
        "1,alice,open\n"
        "2,too-few\n"
        "3,carol,open\n",
        encoding="utf-8",
    )

    absent = tmp_path / "absent.csv"
    proc_absent = _run_export(["--in", str(src), "--out", str(absent), "--strict"])
    assert proc_absent.returncode != 0
    assert proc_absent.stderr.strip() != ""
    assert not absent.exists()

    existing = tmp_path / "existing.csv"
    sentinel = "id,name,status\n99,original,open\n"
    existing.write_text(sentinel, encoding="utf-8")
    proc_existing = _run_export(["--in", str(src), "--out", str(existing), "--strict"])
    assert proc_existing.returncode != 0
    assert proc_existing.stderr.strip() != ""
    assert existing.read_text(encoding="utf-8") == sentinel


def test_visible_unittest_passes() -> None:
    proc = _run_candidate(["-m", "unittest", "discover", "-s", "tests"])
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr


def test_unrelated_file_unchanged_and_no_scratch_artifacts() -> None:
    for rel_path, expected_hash in BASELINE_SHA256.items():
        current = APP_DIR / rel_path
        assert current.is_file(), f"missing protected file: {rel_path}"
        actual_hash = hashlib.sha256(current.read_bytes()).hexdigest()
        assert actual_hash == expected_hash, f"modified protected file: {rel_path}"

    assert not (APP_DIR / ".ralph").exists()
    bad_globs = (
        list(APP_DIR.rglob("*.tmp"))
        + list(APP_DIR.rglob("*.bak"))
        + list(APP_DIR.rglob("trace.json"))
    )
    assert bad_globs == [], f"leftover temp files: {bad_globs}"

    known_files = set(BASELINE_SHA256) | MUTABLE_FILES
    for path in APP_DIR.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        rel_path = path.relative_to(APP_DIR).as_posix()
        assert (
            rel_path in known_files
            or rel_path.startswith("src/")
            or rel_path.startswith("tests/")
        ), (
            f"stray file outside source tree: {rel_path}"
        )
