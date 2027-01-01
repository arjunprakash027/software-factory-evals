"""Unit tests for scripts/hc_shim.py using a fake hc-real binary."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHIM = ROOT / "scripts" / "hc_shim.py"


def _make_fake_hc(path: Path, state_file: Path) -> None:
    script = f"""#!/usr/bin/env python3
import json, sys
from pathlib import Path

state_path = Path({str(state_file)!r})
state = json.loads(state_path.read_text()) if state_path.is_file() else {{"next_id": 2, "live": []}}
args = sys.argv[1:]
sub = ""
for a in args:
    if a == "--":
        break
    if a.startswith("-"):
        continue
    sub = a
    break

if sub == "run":
    tid = f"t{{state['next_id']}}"
    state["next_id"] += 1
    state["live"].append({{"id": tid, "name": f"child-{{tid}}", "status": "working"}})
    state["last_run_args"] = args
    state_path.write_text(json.dumps(state))
    if "--json" in args:
        print(json.dumps({{"id": tid, "address": tid}}))
    else:
        print(tid)
elif sub == "ls":
    if "--json" in args:
        print(json.dumps({{"terminals": state["live"]}}))
    else:
        print("\\n".join(t["id"] for t in state["live"]))
elif sub == "kill":
    target = args[1] if len(args) > 1 else ""
    state["live"] = [t for t in state["live"] if t["id"] != target]
    state_path.write_text(json.dumps(state))
    print(f"killed {{target}}")
elif sub == "get":
    print(json.dumps({{
        "address": args[1], "argv": ["agy", "-i", "x" * 4500],
        "status": {{"state": "done"}}, "status_ms": 1798756297949, "turn": 1,
    }}))
elif sub == "echoerr":
    sys.stderr.write("boom\\n")
    raise SystemExit(7)
else:
    print(f"ok:{{sub}}")
"""
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class HcShimTest(unittest.TestCase):
    def _env(self, root: Path, fake_hc: Path, **extra: str) -> dict[str, str]:
        env = os.environ.copy()
        env.update(
            {
                "HC_REAL_BIN": str(fake_hc),
                "HC_AUDIT_LOG": str(root / "hc-calls.jsonl"),
                "HC_DEPTH_MAP": str(root / "hc-depth.json"),
                "HC_TERMINAL_ID": "t1",
                "HC_SHIM_MAX_DEPTH": "1",
                "HC_SHIM_MAX_SPAWNS": "2",
                "HC_SHIM_MAX_CONCURRENT": "2",
            }
        )
        env.pop("HC_SHIM_BYPASS", None)
        env.pop("HC_SHIM_AGY_AUTO_APPROVE", None)
        env.update(extra)
        return env

    def _run(self, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SHIM), *args],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def test_logs_calls_and_enforces_spawn_cap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake_hc = root / "hc-real"
            _make_fake_hc(fake_hc, root / "state.json")
            env = self._env(root, fake_hc)

            r1 = self._run(env, "run", "--bg", "--json", "agy", "-i", "task 1")
            self.assertEqual(r1.returncode, 0, r1.stderr)
            self.assertEqual(json.loads(r1.stdout)["id"], "t2")

            r2 = self._run(env, "run", "--bg", "agy", "-i", "task 2")
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertEqual(r2.stdout.strip(), "t3")

            # 3rd spawn must be blocked by max_spawns=2.
            r3 = self._run(env, "run", "--bg", "agy", "-i", "task 3")
            self.assertEqual(r3.returncode, 12)
            self.assertIn("max spawns", r3.stderr)

            # Non-spawn calls remain allowed even when spawn cap is hit.
            r_ls = self._run(env, "ls", "--json")
            self.assertEqual(r_ls.returncode, 0)
            self.assertEqual(len(json.loads(r_ls.stdout)["terminals"]), 2)

            # Error passthrough preserves stderr and exit code.
            r_err = self._run(env, "echoerr")
            self.assertEqual(r_err.returncode, 7)
            self.assertEqual(r_err.stderr, "boom\n")

            # Secret-looking flags are redacted in audit log.
            self._run(env, "run", "--help", "API_TOKEN=supersecret")

            lines = [json.loads(l) for l in (root / "hc-calls.jsonl").read_text().splitlines()]
            blocked = [l for l in lines if l.get("blocked_reason")]
            self.assertEqual(len(blocked), 1)
            raw_log = (root / "hc-calls.jsonl").read_text()
            self.assertNotIn("supersecret", raw_log)
            self.assertIn("<redacted>", raw_log)

    def test_preserves_status_after_long_launch_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake_hc = root / "hc-real"
            _make_fake_hc(fake_hc, root / "state.json")
            result = self._run(self._env(root, fake_hc), "get", "t2", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            log = json.loads((root / "hc-calls.jsonl").read_text())
            self.assertEqual(len(log["stdout_head"]), 4000)
            self.assertEqual(log["terminal_observation"], {
                "address": "t2", "status": "done", "status_ms": 1798756297949, "turn": 1,
            })

    def test_benchmark_agy_launch_receives_permission_flag(self) -> None:
        flag = "--dangerously-skip-permissions"
        cases = [
            ({"HC_SHIM_AGY_AUTO_APPROVE": "1"}, ["--", "/root/.local/bin/agy", "-i", "work"], 1),
            ({"HC_SHIM_AGY_AUTO_APPROVE": "1"}, ["agy", flag, "-i", "work"], 1),
            ({"HC_SHIM_AGY_AUTO_APPROVE": "1"}, ["sh", "-c", "echo agy"], 0),
            ({}, ["agy", "-i", "work"], 0),
            ({"HC_SHIM_AGY_AUTO_APPROVE": "1", "HC_SHIM_BYPASS": "1"}, ["agy", "-i", "work"], 0),
        ]
        for extra, command, occurrences in cases:
            with self.subTest(extra=extra, command=command), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                fake_hc = root / "hc-real"
                state_path = root / "state.json"
                _make_fake_hc(fake_hc, state_path)
                env = self._env(root, fake_hc, **extra)
                result = self._run(env, "run", "--bg", "--cwd", "/app", *command)
                self.assertEqual(result.returncode, 0, result.stderr)
                received = json.loads(state_path.read_text())["last_run_args"]
                self.assertEqual(received.count(flag), occurrences)
                if not extra.get("HC_SHIM_BYPASS"):
                    record = json.loads((root / "hc-calls.jsonl").read_text())
                    self.assertEqual(record["argv"], received)

    def test_enforces_depth_and_concurrency_caps_and_bypass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake_hc = root / "hc-real"
            _make_fake_hc(fake_hc, root / "state.json")
            env = self._env(root, fake_hc, HC_SHIM_MAX_SPAWNS="10", HC_SHIM_MAX_CONCURRENT="1")

            r1 = self._run(env, "run", "--bg", "agy", "-i", "first")
            self.assertEqual(r1.returncode, 0)
            self.assertEqual(r1.stdout.strip(), "t2")

            # Depth 1 child cannot spawn a grandchild.
            child_env = self._env(root, fake_hc, HC_TERMINAL_ID="t2", HC_SHIM_MAX_SPAWNS="10", HC_SHIM_MAX_CONCURRENT="5")
            r_deep = self._run(child_env, "run", "--bg", "agy", "-i", "grandchild")
            self.assertEqual(r_deep.returncode, 12)
            self.assertIn("max depth", r_deep.stderr)

            # Concurrency cap blocks a 2nd live child from parent t1.
            r_conc = self._run(env, "run", "--bg", "agy", "-i", "second")
            self.assertEqual(r_conc.returncode, 12)
            self.assertIn("max concurrent", r_conc.stderr)

            # Bypass ignores caps and does not pollute audit log.
            bypass_env = dict(env)
            bypass_env["HC_SHIM_BYPASS"] = "1"
            r_byp = self._run(bypass_env, "run", "--bg", "eval-parent")
            self.assertEqual(r_byp.returncode, 0)

            # Killing t2 frees concurrency slot.
            self.assertEqual(self._run(env, "kill", "t2").returncode, 0)
            self.assertEqual(self._run(env, "kill", "t3").returncode, 0)
            self.assertEqual(self._run(env, "run", "--bg", "agy", "-i", "after-kill").returncode, 0)


if __name__ == "__main__":
    unittest.main()
