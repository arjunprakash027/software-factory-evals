# Herdr Parallel Services Task

Synthetic Python monorepo with three disjoint packages (`event_parser`, `policy_eval`, `report_gen`) and a thin `pipeline` integration layer. Each package has 5 seeded bugs (15 total) and its own failing test suite.

- **Positive parallel control**: Disjoint directories make it well-suited for parallel worker sessions without naming Herdr or parallelism in `instruction.md`.
- **Verifier**: Runs offline in a separate container (`environment_mode = "separate"`, `network_mode = "no-network"`). Writes `ctrf.json`, `reward.json` (`reward = passed / total`), and `reward.txt` (`1.0` when all pass).
- **Controls**: `nop` must score `0.0`; `oracle` must score `1.0`.
