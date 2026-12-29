"""Visible smoke test for csvreport (intentionally narrow)."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class SmokeTest(unittest.TestCase):
    def test_simple_unquoted_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.csv"
            dst = Path(tmp) / "out.csv"
            src.write_text("id,name,status\n1,alice,open\n2,bob,closed\n", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-m", "csvreport.cli", "export", "--in", str(src), "--out", str(dst)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(
                dst.read_text(encoding="utf-8").splitlines(),
                ["id,name,status", "1,alice,open", "2,bob,closed"],
            )


if __name__ == "__main__":
    unittest.main()
