# Anthropic performance take-home

Optimize `KernelBuilder.build_kernel` in `/app/perf_takehome.py`. The [task instructions](instruction.md) define the workload and the files that must stay intact.

## Environment

The agent image uses `python:3.12-slim` and installs Git and Herdr Core. It fetches the pinned starter commit at build time. The agent container has 2 CPUs, 4 GiB of memory, and no GPU. The agent has 15 minutes. The verifier uses 2 CPUs, 4 GiB of memory, and no network. It has 5 minutes.

## Verifier

Harbor copies `/app` to the separate verifier. It compares submitted files with the pinned upstream commit and only accepts changes to `perf_takehome.py`. The verifier runs the candidate kernel builder with limited CPU time as an unprivileged user. A second unprivileged worker runs the emitted instruction data against the trusted simulator on eight fresh random inputs. The agent container does not include the separate verifier files.

Incorrect output, a changed protected file, an extra file, or 147,734 cycles or more gives a reward of `0`. A correct result at 1,500 cycles or fewer gives `1`. Scores between these points use a logarithmic scale. Skylos 5.14.0 findings go into a log.

```text
anthropic-perf-takehome/
├── task.toml               # Task metadata and resource limits
├── instruction.md          # Agent instructions
├── environment/
│   └── Dockerfile          # Container build and pinned starter commit
├── tests/
│   ├── Dockerfile          # Offline verifier image and pinned fixtures
│   ├── test.sh             # Verifier entry point
│   ├── verify.py           # File integrity and reward checks
│   ├── build_kernel.py     # Restricted candidate kernel builder
│   └── score_instructions.py # Restricted simulator and correctness checks
└── solution/
    └── solve.sh            # Reference optimization for Oracle
```

## Run from the repository root

```sh
harbor run -p tasks/anthropic-perf-takehome -a nop
harbor run -p tasks/anthropic-perf-takehome -a oracle
harbor run -p tasks/anthropic-perf-takehome -a antigravity-cli -m google/gemini-helium-medium
```

Expect `0` and 147,734 cycles from Nop. The Oracle solution passes the correctness and file checks and scores `1.0` at 1,363 cycles on Harbor 0.32.0.
