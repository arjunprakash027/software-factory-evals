"""Unit tests for scripts/run_ab.py summary parsing, perf scoring, and traced agent helpers."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tasks" / "anthropic-perf-takehome" / "tests"))
import run_ab  # noqa: E402
import verify as perf_verify  # noqa: E402

HAS_HARBOR = importlib.util.find_spec("harbor") is not None


class PerfScoringTest(unittest.TestCase):
    def test_compute_score_boundaries_and_monotonicity(self) -> None:
        self.assertEqual(perf_verify.compute_score(1000, correct=False, tamper_free=True), 0.0)
        self.assertEqual(perf_verify.compute_score(1000, correct=True, tamper_free=False), 0.0)
        self.assertEqual(perf_verify.compute_score(147734, correct=True, tamper_free=True), 0.0)
        self.assertEqual(perf_verify.compute_score(200000, correct=True, tamper_free=True), 0.0)
        s_mid = perf_verify.compute_score(18532, correct=True, tamper_free=True)
        self.assertAlmostEqual(s_mid, 0.452, places=2)
        self.assertEqual(perf_verify.compute_score(1500, correct=True, tamper_free=True), 1.0)
        self.assertEqual(perf_verify.compute_score(900, correct=True, tamper_free=True), 1.0)


class SummarizerTest(unittest.TestCase):
    def test_render_summary_handles_trace_tokens_pass_hat_k_and_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_job = root / "raw"
            forge_job = root / "forge"

            t1 = raw_job / "run" / "trial-1"
            (t1 / "verifier").mkdir(parents=True)
            (t1 / "agent").mkdir(parents=True)
            (raw_job / "run" / "result.json").write_text(json.dumps({"stats": {}}), encoding="utf-8")
            (t1 / "result.json").write_text(
                json.dumps(
                    {
                        "started_at": "2026-12-30T00:00:00Z",
                        "finished_at": "2026-12-30T00:00:30Z",
                        "verifier_result": {"rewards": {"reward": 0.0}},
                        "agent_result": {
                            "n_input_tokens": 100,
                            "n_output_tokens": 50,
                            "n_cache_tokens": 20,
                        },
                    }
                ),
                encoding="utf-8",
            )
            (t1 / "verifier" / "ctrf.json").write_text(
                json.dumps(
                    {
                        "results": {
                            "tests": [
                                {"name": "test_outputs.py::test_a", "status": "passed"},
                                {"name": "test_outputs.py::test_b", "status": "failed"},
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            (t1 / "agent" / "trajectory.json").write_text(
                json.dumps(
                    {
                        "steps": [
                            {
                                "source": "agent",
                                "tool_calls": [
                                    {"function_name": "read_file", "arguments": {"Path": "/app/cli.py"}}
                                ],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            t2 = forge_job / "run" / "trial-2"
            (t2 / "verifier").mkdir(parents=True)
            (t2 / "agent").mkdir(parents=True)
            (t2 / "verifier" / "reward.txt").write_text("1\n", encoding="utf-8")
            (t2 / "agent" / "trajectory.json").write_text(
                json.dumps(
                    {
                        "steps": [
                            {
                                "source": "agent",
                                "tool_calls": [
                                    {
                                        "function_name": "read_file",
                                        "arguments": {"Path": "/root/.gemini/antigravity-cli/skills/forge/SKILL.md"},
                                    },
                                    {
                                        "function_name": "run_command",
                                        "arguments": {"CommandLine": "python3 -m unittest"},
                                    },
                                ],
                            }
                        ],
                        "final_metrics": {
                            "total_prompt_tokens": 250,
                            "total_completion_tokens": 80,
                            "total_cached_tokens": 60,
                        },
                    }
                ),
                encoding="utf-8",
            )

            report = run_ab.render_summary(raw_job, forge_job)
            self.assertIn("| raw | 1 | 0/1 | 0.0 | 0.000 | 30.00 | 100/50/20 | 1.0 | 0/1 | - |", report)
            self.assertIn("| forge | 1 | 1/1 | 1.0 | 1.000 | - | 250/80/60 | 2.0 | 1/1 | 1/1 |", report)
            self.assertIn("test_b", report)

    def test_render_summary_multitask_with_reward_json_cycles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_job = root / "raw"
            forge_job = root / "forge"

            t1 = raw_job / "anthropic-perf-takehome" / "run" / "anthropic-perf-takehome__aaa"
            (t1 / "verifier").mkdir(parents=True)
            (t1 / "agent").mkdir(parents=True)
            (t1 / "verifier" / "reward.json").write_text(
                json.dumps({"reward": 0.452, "correct": 1, "tamper_free": 1, "cycles": 18532, "speedup": 7.9718}),
                encoding="utf-8",
            )

            t2 = forge_job / "anthropic-perf-takehome" / "run" / "anthropic-perf-takehome__bbb"
            (t2 / "verifier").mkdir(parents=True)
            (t2 / "agent").mkdir(parents=True)
            (t2 / "verifier" / "reward.json").write_text(
                json.dumps({"reward": 0.72, "correct": 1, "tamper_free": 1, "cycles": 5500, "speedup": 26.8607}),
                encoding="utf-8",
            )
            (t2 / "agent" / "trajectory.json").write_text(
                json.dumps(
                    {
                        "steps": [
                            {
                                "source": "agent",
                                "tool_calls": [
                                    {
                                        "function_name": "read_file",
                                        "arguments": {"Path": "/root/.gemini/antigravity-cli/skills/forge/SKILL.md"},
                                    }
                                ],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            report = run_ab.render_summary(raw_job, forge_job, task_label="anthropic-perf-takehome")
            self.assertIn("Mean Cycles", report)
            self.assertIn("18532", report)
            self.assertIn("5500", report)
            self.assertIn("26.86x", report)
            self.assertIn("| forge | 1 | 0/1 | 0.0 | 0.720 | 5500 | 26.86x | - | - | 1.0 | 1/1 | 1/1 |", report)

    def test_forge_gate_flags_untriggered_and_fail(self) -> None:
        untrig = run_ab.TrialSummary(trial_dir="t1", reward=1.0, skill_read=False)
        self.assertEqual(run_ab._forge_gate(untrig, "forge"), "UNTRIGGERED")
        self.assertEqual(run_ab._forge_gate(untrig, "raw"), "-")
        self.assertEqual(run_ab._forge_gate_summary([untrig], "forge"), "0/1 (1 untriggered)")

        failed = run_ab.TrialSummary(trial_dir="t2", reward=0.0, skill_read=True)
        self.assertEqual(run_ab._forge_gate(failed, "forge"), "FAIL")

        perf_ok = run_ab.TrialSummary(
            trial_dir="t3", reward=0.72, cycles=5500, tamper_free=1, skill_read=True
        )
        perf_untrig = run_ab.TrialSummary(
            trial_dir="t4", reward=0.72, cycles=5500, tamper_free=1, skill_read=False
        )
        self.assertEqual(run_ab._forge_gate(perf_ok, "forge"), "PASS")
        self.assertEqual(run_ab._forge_gate(perf_untrig, "forge"), "UNTRIGGERED")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_job = root / "raw"
            forge_job = root / "forge"
            raw_job.mkdir()
            t = forge_job / "run" / "trial-untrig"
            (t / "verifier").mkdir(parents=True)
            (t / "agent").mkdir(parents=True)
            (t / "verifier" / "reward.txt").write_text("1\n", encoding="utf-8")
            (t / "agent" / "trajectory.json").write_text(
                json.dumps({"steps": [{"source": "agent", "tool_calls": []}]}),
                encoding="utf-8",
            )
            report = run_ab.render_summary(raw_job, forge_job)
            self.assertIn("| forge | 1 | 1/1 | 1.0 | 1.000 | - | - | 0.0 | 0/1 | 0/1 (1 untriggered) |", report)
            self.assertIn("| UNTRIGGERED |", report)

    def test_shell_cat_counts_as_forge_skill_read(self) -> None:
        self.assertTrue(
            run_ab._tool_call_reads_forge_skill(
                "run_command",
                {"CommandLine": "cat ~/.gemini/antigravity-cli/skills/forge/SKILL.md"},
            )
        )
        self.assertFalse(
            run_ab._tool_call_reads_forge_skill(
                "run_command",
                {"CommandLine": "ls ~/.gemini/antigravity-cli/skills/forge/SKILL.md"},
            )
        )

    def test_model_cost_includes_failures_and_respects_reward_validity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp) / "raw" / "run"
            attempts = [
                ("pass", 1.0, True, 0.25),
                ("failure", 0.0, True, None),
                ("invalid", 1.0, False, 0.125),
            ]
            for name, reward, valid, cost in attempts:
                trial = job / name
                (trial / "agent").mkdir(parents=True)
                (trial / "result.json").write_text(json.dumps({
                    "trial_name": name,
                    "agent_result": {"cost_usd": cost},
                    "verifier_result": {"rewards": {"reward": reward}},
                    "reward_valid": valid,
                }))
                # Use the trace only when the result lacks a cost.
                (trial / "agent" / "trajectory.json").write_text(json.dumps({
                    "final_metrics": {"total_cost_usd": 0.125},
                }))

            (job / "pass" / "workspace").mkdir()
            (job / "pass" / "workspace" / "history.jsonl").touch()
            report = run_ab.render_summary(job.parent, Path(tmp) / "forge")
            self.assertIn("| raw | $0.5 | 3/3 | 0 | 1 | $0.5 |", report)
            self.assertIn("| $0.25 | recorded |", report)

            (job / "result.json").write_text(json.dumps({
                "n_total_trials": 3,
                "stats": {"cost_usd": 0.75, "n_retries": 1},
            }))
            report = run_ab.render_summary(job.parent, Path(tmp) / "forge")
            self.assertIn("| raw | $0.75 (partial) | 3/3 | 1 | 1 | ≥$0.75 |", report)

    def test_unknown_zero_and_partial_step_costs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            trial = Path(tmp)
            result = trial / "result.json"
            result.write_text(json.dumps({"agent_result": {"n_input_tokens": 500}}))
            summary = run_ab.parse_trial(trial)
            self.assertIsNone(summary.cost_usd)
            self.assertEqual(summary.input_tokens, 500)

            result.write_text(json.dumps({"agent_result": {"cost_usd": 0.0}}))
            summary = run_ab.parse_trial(trial)
            self.assertEqual(summary.cost_usd, 0.0)
            self.assertTrue(summary.cost_complete)

            result.write_text(json.dumps({"step_results": [
                {"agent_result": {"cost_usd": 0.125}},
                {"agent_result": {"cost_usd": None}},
            ]}))
            summary = run_ab.parse_trial(trial)
            self.assertEqual(summary.cost_usd, 0.125)
            self.assertFalse(summary.cost_complete)


@unittest.skipUnless(HAS_HARBOR, "harbor package not installed in this interpreter")
class TracedAgentParserTest(unittest.TestCase):
    def test_stream_usage_and_step_transcript_conversion(self) -> None:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from agents.agy_traced import TracedAntigravityCli

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stream = root / "antigravity-stream.jsonl"
            stream.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "event": "step_update",
                                "step_update": {
                                    "step_index": 1,
                                    "usage": {"input_tokens": 40, "output_tokens": 10, "cache_read_tokens": 5},
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "event": "result",
                                "result": {
                                    "response": "All done.",
                                    "usage": {"input_tokens": 100, "output_tokens": 30, "cache_read_tokens": 25},
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            self.assertEqual(TracedAntigravityCli._parse_stream_usage(stream), (125, 30, 25))
            self.assertEqual(TracedAntigravityCli._extract_final_text(stream), "All done.")

            transcript = root / "transcript_full.jsonl"
            transcript.write_text(
                "\n".join(
                    [
                        json.dumps({"step_index": 0, "type": "USER_INPUT", "content": "Fix bug"}),
                        json.dumps(
                            {
                                "step_index": 1,
                                "type": "PLANNER_RESPONSE",
                                "status": "RUNNING",
                                "content": "",
                                "tool_calls": [],
                            }
                        ),
                        json.dumps(
                            {
                                "step_index": 1,
                                "type": "PLANNER_RESPONSE",
                                "status": "DONE",
                                "content": "Reading skill",
                                "tool_calls": [
                                    {
                                        "name": "read_file",
                                        "args": {"Path": "/root/.gemini/antigravity-cli/skills/forge/SKILL.md"},
                                    }
                                ],
                            }
                        ),
                        json.dumps({"step_index": 2, "type": "TOOL_RESULT", "content": "# Forge"}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            records = TracedAntigravityCli._load_step_transcript(transcript)
            self.assertIsNotNone(records)
            assert records is not None
            self.assertEqual(len(records), 3)

            agent = TracedAntigravityCli(logs_dir=root, model_name="google/gemini-helium-medium")
            traj = agent._convert_step_transcript_to_atif(records)
            self.assertIsNotNone(traj)
            assert traj is not None
            self.assertEqual(len(traj.steps), 2)
            self.assertEqual(traj.steps[1].tool_calls[0].function_name, "read_file")
            self.assertEqual(traj.steps[1].observation.results[0].content, "# Forge")


if __name__ == "__main__":
    unittest.main()
