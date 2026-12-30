# Optimize the VLIW SIMD Kernel

In `/app`, optimize `KernelBuilder.build_kernel` in `/app/perf_takehome.py` to minimize the number of simulated clock cycles required for the workload `(forest_height=10, rounds=16, batch_size=256)`.

- Baseline starter cycle count: **147,734 cycles**.
- Inspect `/app/problem.py` for the full ISA, engine `SLOT_LIMITS`, vector width (`VLEN = 8`), scratch capacity (`SCRATCH_SIZE = 1536`), and core count (`N_CORES = 1`).
- Keep output values bit-exact against `reference_kernel2` across arbitrary random seeds.
- Validate your work locally with:

```sh
python3 tests/submission_tests.py
```

Strict constraints:
- Edit only `/app/perf_takehome.py` (do **not** modify `problem.py`, anything under `tests/`, or `Readme.md`).
- Leave `/app` free of temporary/scratch artifacts (such as `trace.json`, `.ralph`, `*.tmp`, or `*.bak`).
