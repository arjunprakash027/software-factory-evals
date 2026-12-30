"""Build candidate instructions in a restricted process."""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

candidate_path = Path(sys.argv[1])
reference_path = Path(sys.argv[2])
output_path = Path(sys.argv[3])
frozen_path = reference_path / "tests" / "frozen_problem.py"
frozen_dir = Path(tempfile.mkdtemp(prefix="harbor-frozen-problem-"))
shutil.copyfile(frozen_path, frozen_dir / "frozen_problem.py")
shutil.copyfile(frozen_path, frozen_dir / "problem.py")
sys.path.insert(0, str(frozen_dir))

frozen_spec = importlib.util.spec_from_file_location(
    "frozen_problem", frozen_dir / "frozen_problem.py"
)
if frozen_spec is None or frozen_spec.loader is None:
    raise RuntimeError("Could not load the trusted frozen simulator")
frozen_module = importlib.util.module_from_spec(frozen_spec)
sys.modules["frozen_problem"] = frozen_module
frozen_spec.loader.exec_module(frozen_module)
sys.modules["problem"] = frozen_module

spec = importlib.util.spec_from_file_location("candidate_kernel", candidate_path)
if spec is None or spec.loader is None:
    raise RuntimeError("Could not load the candidate module")
candidate = importlib.util.module_from_spec(spec)
sys.modules["candidate_kernel"] = candidate
spec.loader.exec_module(candidate)

builder = candidate.KernelBuilder()
builder.build_kernel(10, 2**11 - 1, 256, 16)
with output_path.open("w", encoding="utf-8") as output:
    json.dump(builder.instrs, output)
