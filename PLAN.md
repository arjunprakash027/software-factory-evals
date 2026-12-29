# Software Factory Eval — Plan

## Goal
Build one small, deterministic Harbor eval (`tasks/csv-report-fix`) with native Linux `herdr-core` (`hc`) installed inside the container, verify `nop` = 0.0 and `oracle` = 1.0, verify `agy` (`antigravity-cli`) headless auth and `--skill` wiring, and run paired A/B trials (`raw` vs `forge`) to measure whether Forge improves pass rate, edge-case completeness, and hygiene.

## Strategy
- **Greenfield**: prove one complete Harbor evaluation workflow end to end before adding more tasks.
- **Goal**: reproduce the four seeded CLI bugs, verify deterministic held-out fixes, and compare raw `agy` against `agy` with Forge skills.

## Non-goals
- Multi-task benchmark suite.
- Cloud sandbox providers.
- Modifying installed Harbor site-packages.
- Global installs, publishing, or git push.
- Mounting host `HC_TERMINAL_SOCKET` or host `~/.gemini` into containers.

## Ordered Slices & Check IDs
1. `make_check`: `make check` passes (syntax checks, starter smoke test, `run_ab.py` summarizer unit test).
2. `docker_hc`: Docker image builds on `linux/aarch64`, Linux `hc` runs, `hc server start` works, a terminal gets `herdr.space=eval`, and skill symlinks exist.
3. `nop_fails`: `harbor run -p tasks/csv-report-fix -a nop` scores `0.0`.
4. `oracle_passes`: `harbor run -p tasks/csv-report-fix -a oracle` scores `1.0`.
5. `agy_skill_wire`: 1-trial `antigravity-cli` smoke with `AGY_FORCE_AUTH_JSON=1` and `--skill` confirms headless auth, model execution, and skill discovery.
6. `ab_run`: Paired `k=3` sequential A/B run (`raw` vs `forge`) completes and generates `results/ab-summary.md` from actual trial logs and CTRF outputs.

## Proof Mapping
- `make_check`: `make check` exits 0.
- `docker_hc`: disposable `docker run --rm` check confirms `hc --version`, `hc server start`, `hc label`, `hc get`, and skill symlink layout.
- `nop_fails`: `jobs/ctrl-nop` verifier `reward.txt` is `0` / mean reward `0.0`.
- `oracle_passes`: `jobs/ctrl-oracle` verifier `reward.txt` is `1` / mean reward `1.0`.
- `agy_skill_wire`: `jobs/smoke-agy-forge` succeeds with auth, expected model, and skill discovery evidence in agent logs.
- `ab_run`: `results/ab-summary.md` reports verified pass rates, duration, token metrics (if emitted), skill activation, and failing test IDs for all 6 trials.

## Rollback Boundary & Stop Conditions
- All writes stay under `/Users/arjunprakashrao/Drive/projects/evals/software-factory` (plus private Forge state under the conversation scratch directory).
- Stop and re-plan if:
  - Linux `hc` fails to install or run `hc server start` in Docker.
  - `AGY_FORCE_AUTH_JSON=1` fails headless auth or rejects the requested model.
  - `--skill` skills are not discovered by `agy` inside the container.
  - `nop` != `0.0` or `oracle` != `1.0` after 2 attempts.
  - A single `agy` trial exceeds 5 minutes.
