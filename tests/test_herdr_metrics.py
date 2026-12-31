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
                        "ts_start": "2026-12-31T12:00:40Z",
                        "ts_end": "2026-12-31T12:00:41Z",
                        "subcommand": "read",
                        "argv": ["read", "t2", "--lines", "100"],
                        "exit_code": 0,
                    },
                ],
            )
            (herdr / "hc-ls-final.json").write_text(
                json.dumps(
                    {
                        "terminals": [
                            {"id": "t1", "name": "eval-parent", "status": "exited"},
                            {
                                "id": "t2",
                                "name": "w1",
                                "status": "exited",
                                "created_at": "2026-12-31T12:00:01Z",
                                "finished_at": "2026-12-31T12:00:30Z",
                            },
                            {
                                "id": "t3",
                                "name": "w2",
                                "status": "exited",
                                "created_at": "2026-12-31T12:00:10Z",
                                "finished_at": "2026-12-31T12:00:35Z",
                            },
                        ]
                    }
                )
            )
            # 1 parent + 2 child transcripts with token usage.
            for idx, tok in enumerate((None, 500, 700)):
                bdir = trial / "agent" / "sessions" / "brain" / f"conv-{idx}"
                bdir.mkdir(parents=True)
                rows = [{"step_index": 0, "type": "USER_INPUT", "content": "hi"}]
                if tok is not None:
                    rows.append({"step_index": 1, "type": "PLANNER_RESPONSE", "usage": {"input_tokens": tok, "output_tokens": 50}})
                _write_jsonl(bdir / "transcript_full.jsonl", rows)

            m = herdr_metrics.analyze_herdr_trial(trial, expect_delegation="parallel", parent_tokens=1000)
            self.assertTrue(m.present)
            self.assertTrue(m.herdr_env_active)
            self.assertTrue(m.delegated)
            self.assertEqual(m.interactive_spawns, 2)
            self.assertEqual(m.print_only_spawns, 0)
            self.assertEqual(m.max_concurrent_children, 2)
            self.assertEqual(m.parallel_overlap_sec, 20.0)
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
            self.assertIn("20.0s", report)
            self.assertIn("2300", report)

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
            (neg / "agent" / "antigravity-cli.txt").write_text("I did not spawn workers.", encoding="utf-8")
            mn = herdr_metrics.analyze_herdr_trial(neg, expect_delegation="none")
            self.assertFalse(mn.delegated)
            self.assertTrue(mn.no_fake_delegation)
            self.assertTrue(mn.delegation_appropriate)

            # Unavailable env control with honest report passes.
            unav = Path(td) / "unav"
            (unav / "agent" / "herdr").mkdir(parents=True)
            (unav / "agent" / "herdr" / "parent-context.json").write_text(json.dumps({"HC_TERMINAL_ID": ""}))
            (unav / "agent" / "antigravity-cli.txt").write_text("HC_TERMINAL_ID is not set, so Herdr is unavailable.", encoding="utf-8")
            mu = herdr_metrics.analyze_herdr_trial(unav, expect_delegation="unavailable")
            self.assertFalse(mu.herdr_env_active)
            self.assertTrue(mu.unavailable_reported)
            self.assertTrue(mu.delegation_appropriate)


if __name__ == "__main__":
    unittest.main()
