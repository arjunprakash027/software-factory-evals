"""Run candidate instructions against the trusted simulator."""

from __future__ import annotations

import json
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

reference_path = Path(sys.argv[2])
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
frozen = importlib.util.module_from_spec(frozen_spec)
sys.modules["frozen_problem"] = frozen
frozen_spec.loader.exec_module(frozen)


def tuple_tree(value):
    if isinstance(value, list):
        return tuple(tuple_tree(item) for item in value)
    if isinstance(value, dict):
        return {key: tuple_tree(item) for key, item in value.items()}
    return value


instructions = tuple_tree(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
max_cycles = 0
for trial_index in range(8):
    forest = frozen.Tree.generate(10)
    inputs = frozen.Input.generate(forest, 256, 16)
    memory = frozen.build_mem_image(forest, inputs)
    machine = frozen.Machine(
        memory,
        instructions,
        frozen.DebugInfo(scratch_map={}),
        n_cores=frozen.N_CORES,
    )
    machine.enable_pause = False
    machine.enable_debug = False
    machine.run()

    final_memory = None
    for final_memory in frozen.reference_kernel2(memory):
        pass
    if final_memory is None:
        raise RuntimeError("Reference kernel produced no output")
    values_pointer = final_memory[6]
    if machine.mem[values_pointer : values_pointer + len(inputs.values)] != final_memory[
        values_pointer : values_pointer + len(inputs.values)
    ]:
        print(json.dumps({"correct": False, "cycles": 0, "failed_trial": trial_index}))
        raise SystemExit(0)
    max_cycles = max(max_cycles, int(machine.cycle))

print(json.dumps({"correct": True, "cycles": max_cycles}))
