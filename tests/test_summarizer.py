"""Unit tests for scripts/run_ab.py summary parsing."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import run_ab  # noqa: E402


class SummarizerTest(unittest.TestCase):
    def test_render_summary_handles_pass_fail_and_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_job = root / "raw"
            forge_job = root / "forge"

            t1 = raw_job / "run" / "trial-1"
            (t1 / "verifier").mkdir(parents=True)
            (t1 / "agent").mkdir(parents=True)
            # Mirror Harbor's real layout: job-level result.json exists in run/.
            (raw_job / "run" / "result.json").write_text(json.dumps({"stats": {}}), encoding="utf-8")
            (t1 / "result.json").write_text(
                json.dumps(
                    {
                        "started_at": "2026-12-30T00:00:00Z",
                        "finished_at": "2026-12-30T00:00:30Z",
                        "verifier_result": {"rewards": {"reward": 0.0}},
                        "agent_result": {"n_input_tokens": 100, "n_output_tokens": 50},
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

            t2 = forge_job / "run" / "trial-2"
            (t2 / "verifier").mkdir(parents=True)
            (t2 / "agent").mkdir(parents=True)
            (t2 / "verifier" / "reward.txt").write_text("1\n", encoding="utf-8")
            (t2 / "agent" / "antigravity-cli.txt").write_text("Loaded forge skill\n", encoding="utf-8")

            report = run_ab.render_summary(raw_job, forge_job)
            self.assertIn("| raw | 1 | 0/1 | 0.000 | 30.00 | 150.0 | 0/1 |", report)
            self.assertIn("| forge | 1 | 1/1 | 1.000 | - | - | 1/1 |", report)
            self.assertIn("test_b", report)


if __name__ == "__main__":
    unittest.main()
