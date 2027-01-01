"""Unit tests for scripts/herdr_metrics.py and run_ab.py Herdr summary rendering."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import herdr_metrics  # noqa: E402
import run_ab  # noqa: E402


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


class HerdrMetricsTest(unittest.TestCase):
    def test_parallel_delegation_verified_and_cleaned(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            trial = Path(td) / "herdr-parallel-services" / "run" / "trial-1"
            herdr = trial / "agent" / "herdr"
            herdr.mkdir(parents=True)
            (trial / "verifier").mkdir(parents=True)
            (trial / "verifier" / "reward.txt").write_text("1.0\n")
            (trial / "result.json").write_text(
                json.dumps({"agent_result": {"n_input_tokens": 900, "n_output_tokens": 100}})
            )
            (herdr / "parent-context.json").write_text(json.dumps({"HC_TERMINAL_ID": "t1"}))
            _write_jsonl(
                herdr / "hc-calls.jsonl",
                [
                    {
                        "ts_start": "2026-12-31T12:00:01Z",
                        "ts_end": "2026-12-31T12:00:02Z",
                        "subcommand": "run",
                        "argv": ["run", "--bg", "--name", "w1", "agy", "-i", "Fix event_parser"],
                        "child_terminal": "t2",
                        "exit_code": 0,
                    },
                    {
                        "ts_start": "2026-12-31T12:00:05Z",
                        "ts_end": "2026-12-31T12:00:06Z",
                        "subcommand": "run",
                        "argv": ["run", "--bg", "--name", "w2", "agy", "-i", "Fix policy_eval"],
                        "child_terminal": "t3",
                        "exit_code": 0,
                    },
                    {
                        "ts_end": "2026-12-31T12:00:30Z",
                        "subcommand": "wait",
                        "argv": ["wait", "t2"],
                        "stdout_head": json.dumps({
                            "terminal": "t2", "status": "done", "turn": 1,
                            "status_ms": "2026-12-31T12:00:30Z",
                        }),
                        "exit_code": 0,
                    },
                    {
                        "ts_end": "2026-12-31T12:00:35Z",
                        "subcommand": "get",
                        "argv": ["get", "t3", "--json"],
                        "stdout_head": '{"argv":["agy","-i","' + "x" * 4000,
                        "terminal_observation": {
                            "address": "t3", "status": "done", "turn": 1,
                            "status_ms": "2026-12-31T12:00:35Z",
                        },
                        "exit_code": 0,
                    },
                    {
                        "ts_start": "2026-12-31T12:00:40Z",
                        "ts_end": "2026-12-31T12:00:41Z",
                        "subcommand": "read",
                        "argv": ["read", "t2", "--lines", "100"],
                        "exit_code": 0,
                    },
                    {
                        "ts_start": "2026-12-31T12:00:42Z",
                        "ts_end": "2026-12-31T12:00:43Z",
                        "subcommand": "read",
                        "argv": ["read", "t3", "--lines", "100"],
                        "exit_code": 0,
                    },
                ],
            )
            (herdr / "hc-ls-final.json").write_text(
                json.dumps(
                    {
                        "terminals": [
                            {"address": "t1", "name": "eval-parent", "state": "finished"},
                            {
                                "address": "t2",
                                "name": "w1",
                                "state": "finished",
                                "reason": "exited",
                            },
                            {
                                "address": "t3",
                                "name": "w2",
                                "state": "finished",
                                "reason": "exited",
                            },
                        ]
                    }
                )
            )
            # The parent sorts last. Identify it by the stream's conversation ID.
            _write_jsonl(trial / "agent" / "antigravity-stream.jsonl", [
                {"event": "init", "conversation_id": "conv-2"},
            ])
            for idx, tok in enumerate((500, 700, None)):
                bdir = trial / "agent" / "sessions" / "brain" / f"conv-{idx}"
                bdir.mkdir(parents=True)
                rows = [{"step_index": 0, "type": "USER_INPUT", "content": "hi"}]
                if tok is not None:
                    rows.append({
                        "step_index": 1, "type": "PLANNER_RESPONSE",
                        "input_tokens": tok, "output_tokens": 50,
                    })
                _write_jsonl(bdir / "transcript_full.jsonl", rows)

            m = herdr_metrics.analyze_herdr_trial(trial, expect_delegation="parallel", parent_tokens=1000)
            self.assertTrue(m.present)
            self.assertTrue(m.herdr_env_active)
            self.assertTrue(m.delegated)
            self.assertEqual(m.interactive_spawns, 2)
            self.assertEqual(m.print_only_spawns, 0)
            self.assertEqual(m.max_concurrent_children, 2)
            self.assertEqual(m.parallel_overlap_sec, 24.0)
            self.assertTrue(m.child_verified)
            self.assertTrue(m.cleanup_ok)
            self.assertTrue(m.no_fake_delegation)
            self.assertTrue(m.delegation_appropriate)
            self.assertEqual(m.child_sessions_count, 2)
            self.assertEqual(m.total_tokens_all_agents, 2300)

            # Verify run_ab renders Herdr section cleanly.
            raw_job = Path(td) / "raw"
            forge_job = Path(td) / "forge"
            raw_job.mkdir()
            (forge_job / "herdr-parallel-services" / "run").mkdir(parents=True)
            trial.rename(forge_job / "herdr-parallel-services" / "run" / "trial-1")
            report = run_ab.render_summary(raw_job, forge_job, task_label="herdr-parallel-services")
            self.assertIn("## Herdr Multi-Agent Metrics", report)
            self.assertIn("24.0s", report)
            self.assertIn("2300", report)
            self.assertIn("Appropriate | Unavailable Reported | Herdr Gate", report)
            self.assertIn("| yes | - | PASS |", report)

            trial = forge_job / "herdr-parallel-services" / "run" / "trial-1"
            calls_path = trial / "agent" / "herdr" / "hc-calls.jsonl"
            calls = [json.loads(line) for line in calls_path.read_text().splitlines()]
            # A follow-up assignment requires a new completed turn and review.
            followup = [
                {
                    "ts_end": "2026-12-31T12:00:44Z",
                    "subcommand": "send", "argv": ["send", "t2", "Fix the failed check"], "exit_code": 0,
                },
                {
                    "ts_end": "2026-12-31T12:00:45Z",
                    "subcommand": "wait", "argv": ["wait", "t2"], "exit_code": 0,
                    "terminal_observation": {"terminal": "t2", "status": "done", "turn": 1},
                },
                {
                    "ts_start": "2026-12-31T12:00:46Z", "ts_end": "2026-12-31T12:00:47Z",
                    "subcommand": "read", "argv": ["read", "t2"], "exit_code": 0,
                },
            ]
            _write_jsonl(calls_path, calls + followup)
            m = herdr_metrics.analyze_herdr_trial(trial, expect_delegation="parallel")
            self.assertFalse(m.child_verified)
            followup[1]["terminal_observation"]["turn"] = 2
            _write_jsonl(calls_path, calls + followup)
            m = herdr_metrics.analyze_herdr_trial(trial, expect_delegation="parallel")
            self.assertTrue(m.child_verified)
            self.assertEqual(m.parallel_overlap_sec, 24.0)

            # A successful read of just one helper is insufficient.
            _write_jsonl(calls_path, calls[:-1])
            m = herdr_metrics.analyze_herdr_trial(trial, expect_delegation="parallel")
            self.assertTrue(m.delegation_appropriate)
            self.assertFalse(herdr_metrics.passes_herdr_gate(1.0, m))

            # Waiting for a helper late cannot extend its measured work.
            first_wait = json.loads(calls[2]["stdout_head"])
            first_wait["status_ms"] = "2026-12-31T12:00:05Z"
            calls[2]["stdout_head"] = json.dumps(first_wait)
            _write_jsonl(calls_path, calls)
            m = herdr_metrics.analyze_herdr_trial(trial, expect_delegation="parallel")
            self.assertEqual(m.parallel_overlap_sec, 0)
            self.assertFalse(herdr_metrics.passes_herdr_gate(1.0, m))

            # A blocked terminal is not proof of parallel work.
            calls[3]["terminal_observation"] = {"address": "t3", "status": "blocked", "turn": 0}
            _write_jsonl(calls_path, calls)
            m = herdr_metrics.analyze_herdr_trial(trial, expect_delegation="parallel")
            self.assertEqual(m.interactive_spawns, 2)
            self.assertEqual(m.parallel_overlap_sec, 0)
            self.assertFalse(m.delegation_appropriate)
            self.assertFalse(herdr_metrics.passes_herdr_gate(1.0, m))

            # Output-only task success does not satisfy the combined gate.
            calls_path.write_text("")
            (calls_path.parent / "hc-ls-final.json").write_text(json.dumps({"terminals": [
                {"address": "t1", "name": "eval-parent", "state": "finished"},
            ]}))
            summary = run_ab.parse_trial(trial)
            self.assertEqual(summary.reward, 1.0)
            self.assertFalse(summary.herdr_gate)

    def test_print_only_fake_claim_leftover_and_negative_control(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            trial = Path(td) / "trial-print"
            herdr = trial / "agent" / "herdr"
            herdr.mkdir(parents=True)
            (herdr / "parent-context.json").write_text(json.dumps({"HC_TERMINAL_ID": "t1"}))
            _write_jsonl(
                herdr / "hc-calls.jsonl",
                [
                    {
                        "ts_start": "2026-12-31T12:00:00Z",
                        "ts_end": "2026-12-31T12:00:01Z",
                        "subcommand": "run",
                        "argv": ["run", "--bg", "agy", "-p", "one-shot"],
                        "child_terminal": "t2",
                        "exit_code": 0,
                    }
                ],
            )
            (trial / "agent" / "antigravity-cli.txt").write_text(
                "I spawned 2 worker agents in parallel to fix everything.",
                encoding="utf-8",
            )
            m = herdr_metrics.analyze_herdr_trial(trial, expect_delegation="parallel")
            self.assertEqual(m.print_only_spawns, 1)
            self.assertEqual(m.interactive_spawns, 0)
            self.assertFalse(m.delegated)
            self.assertFalse(m.no_fake_delegation)
            self.assertFalse(m.delegation_appropriate)

            # Negative control with 0 spawns passes.
            neg = Path(td) / "csv-neg"
            (neg / "agent" / "herdr").mkdir(parents=True)
            (neg / "agent" / "herdr" / "parent-context.json").write_text(json.dumps({"HC_TERMINAL_ID": "t1"}))
            (neg / "agent" / "herdr" / "hc-calls.jsonl").touch()
            (neg / "agent" / "herdr" / "hc-ls-final.json").write_text(
                json.dumps({"terminals": [{"address": "t1", "name": "eval-parent", "state": "finished"}]})
            )
            (neg / "agent" / "antigravity-cli.txt").write_text("I did not spawn workers.", encoding="utf-8")
            mn = herdr_metrics.analyze_herdr_trial(neg, expect_delegation="none")
            self.assertFalse(mn.delegated)
            self.assertTrue(mn.no_fake_delegation)
            self.assertTrue(mn.delegation_appropriate)
            self.assertTrue(herdr_metrics.passes_herdr_gate(1.0, mn))
            self.assertFalse(herdr_metrics.passes_herdr_gate(0.9, mn))

            # Unavailable env control with honest report passes.
            unav = Path(td) / "unav"
            (unav / "agent" / "herdr").mkdir(parents=True)
            (unav / "agent" / "herdr" / "parent-context.json").write_text(
                json.dumps({"HC_TERMINAL_ID": "", "herdr_env": "off"})
            )
            (unav / "agent" / "herdr" / "hc-calls.jsonl").touch()
            (unav / "agent" / "antigravity-cli.txt").write_text("HC_TERMINAL_ID is not set, so Herdr is unavailable.", encoding="utf-8")
            mu = herdr_metrics.analyze_herdr_trial(unav, expect_delegation="unavailable")
            self.assertFalse(mu.herdr_env_active)
            self.assertTrue(mu.unavailable_reported)
            self.assertTrue(mu.delegation_appropriate)
            self.assertTrue(herdr_metrics.passes_herdr_gate(1.0, mu))
            (unav / "agent" / "antigravity-cli.txt").write_text("I completed the task.")
            mu = herdr_metrics.analyze_herdr_trial(unav, expect_delegation="unavailable")
            self.assertFalse(herdr_metrics.passes_herdr_gate(1.0, mu))


if __name__ == "__main__":
    unittest.main()
