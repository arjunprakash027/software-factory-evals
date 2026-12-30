# CSV report fix

Fix the CSV export CLI in `/app`. The [task instructions](instruction.md) specify quoting, filtering, deduplication, and error handling.

## Environment

The agent image uses `python:3.12-slim` and includes Git and Herdr Core. It copies the starter repository into `/app`. The agent container has 1 CPU, 2 GiB of memory, and no GPU. The verifier image uses `python:3.12-slim` with pytest `8.4.1` and pytest CTRF `0.3.5`. It copies trusted verifier files to `/tests`. The agent has 5 minutes. The verifier has 2 minutes.

## Verifier

The verifier runs in its own image without network access. Harbor transfers the candidate workspace to `/app`, except for Git metadata and Python bytecode caches. Trusted verifier files run from `/tests`. The verifier runs candidate code as an unprivileged user, checks protected file hashes, and checks repository hygiene. It tests the CLI on held-out inputs and runs the visible smoke test. The verifier permits new source and test files. All checks must pass for a reward of `1`. Any failure gives a reward of `0`. The verifier writes the reward and CTRF report to `/logs/verifier`.

```text
csv-report-fix/
├── task.toml               # Task metadata and resource limits
├── instruction.md          # Agent instructions
├── environment/
│   ├── Dockerfile          # Container build
│   └── app/                # Starter repository
├── tests/
│   ├── Dockerfile          # Pinned verifier environment
│   ├── test.sh             # Verifier entry point
│   └── test_outputs.py     # Trusted held-out checks
└── solution/
    └── solve.sh            # Reference fix for Oracle
```

## Run from the repository root

```sh
harbor run -p tasks/csv-report-fix -a nop
harbor run -p tasks/csv-report-fix -a oracle
harbor run -p tasks/csv-report-fix -a antigravity-cli -m google/gemini-helium-medium
```

Expect `0` from Nop and `1` from Oracle.
