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

## Track 0 Slice (Traced `agy` Adapter)
- **Goal**: Capture ATIF tool trajectories, stream-json token counts, `pass^k`, and verified `forge/SKILL.md` reads via repo-local `agents/agy_traced.py` without modifying global Harbor site-packages.
- **Check IDs**:
  1. `track0_make_check`: `make check` passes under both system Python and Harbor's Python 3.13 venv.
  2. `track0_import`: Harbor's `import_class("agents.agy_traced:TracedAntigravityCli")` succeeds with `PYTHONPATH=.`.
  3. `track0_live_trace`: `k=1` raw + forge smoke on `csv-report-fix` (`google/gemini-helium-medium`) produces valid `trajectory.json`, non-zero tokens, and `results/track0-trace-summary.md`.
- **Rollback boundary**: confined to `agents/`, `scripts/run_ab.py`, `tests/test_summarizer.py`, `Makefile`, `PLAN.md`, `BENCHMARK_PLAN.md`, and `results/track0-trace-summary.md`.

## Track 2 & Track 3 Slices (`anthropic-perf-takehome` + Terminal-Bench 2.0 Sci)
- **Goal**: Add a continuous Frontier optimization benchmark (`tasks/anthropic-perf-takehome`, pinned commit `5452f74bd977807ac2e74f3d29432b9df6f25197`, 15 min/trial) with tamper-proof frozen verification (+ `skylos` audit log), pre-flight 2 external `terminal-bench@2.0` scientific tasks (`largest-eigenval`, `raman-fitting`), extend `scripts/run_ab.py` for multi-task continuous scoring, and run traced `k=1` A/B smoke tests (`google/gemini-helium-medium`).
- **Check IDs**:
  1. `make_check`: `make check` passes under system Python and Harbor's Python 3.13 venv.
  2. `perf_nop`: `anthropic-perf-takehome` `nop` control passes correctness at `147734` cycles, `tamper_free=1`, `reward=0.0`.
  3. `perf_oracle`: `anthropic-perf-takehome` `oracle` control passes correctness at `< 25000` cycles, `tamper_free=1`, `reward > 0.35`.
  4. `tb2_oracle`: `terminal-bench@2.0` `oracle` passes `largest-eigenval` (`1.0`) and `raman-fitting` (`1.0`) on ARM64 Docker.
  5. `tb2_ab_traced`: Traced `k=1` raw vs forge A/B on `largest-eigenval` and `raman-fitting` completes and writes `results/tb2-ab-summary.md`.
  6. `perf_ab_traced`: Traced `k=1` raw vs forge A/B on `anthropic-perf-takehome` completes and writes `results/perf-ab-summary.md`.
- **Rollback boundary**: confined to `tasks/anthropic-perf-takehome/`, `scripts/run_ab.py`, `tests/test_summarizer.py`, `Makefile`, `PLAN.md`, `BENCHMARK_PLAN.md`, and `results/`.

## Harbor Task Review

- Review both local tasks against Harbor's `create-task` skill. The Terminal-Bench tasks come from an external dataset.
- Document the task layout, environment, and verifier for each local task. The initial review used shared verifiers to inspect `/app`.
- Keep the performance task's continuous reward. Its Oracle demonstrates a correct speedup and is subject to the same score as other solutions.
- Run `make check`, validate each task with the installed Harbor CLI, and run Nop and Oracle controls when Docker is available. Compare with saved control results if Docker access is blocked.

## Verifier Isolation and Oracle Acceptance

- Use Harbor 0.32.0 for lint and control runs. Give each task a separate verifier image and pass candidate files through Harbor artifacts. Keep reference fixtures in the verifier image.
- Pin Skylos to an exact version. Keep the performance score curve and aim for an Oracle result of 1,500 cycles or fewer.
- Run `make check` and `uvx --from harbor==0.32.0 harbor lint tasks/csv-report-fix tasks/anthropic-perf-takehome`. Verify Nop gives zero reward on both tasks and Oracle gives full reward on both before pushing.

## Rollback Boundary & Stop Conditions
- All writes stay under `/Users/arjunprakashrao/Drive/projects/evals/software-factory` (plus private Forge state under the conversation scratch directory).
- Stop and re-plan if:
  - Linux `hc` fails to install or run `hc server start` in Docker.
  - `AGY_FORCE_AUTH_JSON=1` fails headless auth or rejects the requested model.
  - `--skill` skills are not discovered by `agy` inside the container.
  - `nop` != `0.0` or `oracle` != `1.0` after 2 attempts.
  - A single `agy` trial exceeds 5 minutes.

## Herdr Helper Benchmark

- Keep the task prompts free of delegation hints. Keep the task reward separate from the Herdr Gate.
- Score completion, parent review, and cleanup from the Herdr audit records and final terminal list.
- Test the scorer against the saved zero-helper run and the archived interactive smoke logs.
- Run a fresh interactive smoke test before the skill trials. Check that each helper completes work and the parent reviews it.
- Run the positive tasks and both controls at `k=1`. Run `k=3` after the smoke test and controls pass.
- Promote the experiment skill only with trigger recall of at least 0.8, zero false triggers, and clean review and cleanup.

Use the experiment skill for the first live smoke test:

```sh
python3 scripts/run_ab.py --ab --herdr-env on --k 1 \
  --task herdr-parallel-services --treatment-label auto-herdr \
  --arm-skills experiments/skills-auto-herdr/auto-herdr \
  --out results/herdr-auto-smoke.md
```

Inspect `hc-calls.jsonl` for child completion timestamps and parent reads. Inspect `hc-ls-final.json` for leftover terminals.

The first live smoke passed the task tests and made zero Herdr calls. The trace contains no read of the experiment skill.
Use `HERDR_SMOKE_INTAKE=1` for the next smoke. This adds an intake rule to the disposable workspace and leaves the task prompt intact.
Check `skill-setup.json` for the registered skill path. Then check the trace for the skill read and the Herdr audit for helper activity.
Run the skill-only benchmark without `HERDR_SMOKE_INTAKE` before comparing recall or promoting the skill.

The second smoke started two helpers together. Both stopped at the `/app` trust dialog before their first turn.
The parent read the blocked terminals, removed them, and missed a parser recovery case.
Check `child-setup.json` for the trust configuration. Verify that each helper completes a turn and the parent reads both results.
Use terminal timestamps after startup when checking work overlap. A blocked terminal does not prove that a helper worked.

The third smoke verified parallel helper work and cleanup. The task lost one test because the parser discarded a valid record after an incomplete object.
The guided smoke now checks parser recovery during the helper assignment and again during parent review. Keep this check out of the skill-only benchmark.
If the parent sends a correction, verify the helper's new turn before accepting the result.
Use the parent stream's conversation ID to identify its transcript. A helper can finish and write its transcript before the parent does.

The guided review smoke reached full reward with two verified helpers. Its audit shows the permission flag on both helper launches.
Keep permission auto-approval on the Antigravity commands inside the benchmark container. The adapter sets the parent flag directly.
The container audit shim adds the same flag to direct Antigravity helper launches. It records the arguments sent to the launcher.
Check the parent context and the helper arguments on the next smoke. Require both permission checks and the Herdr Gate to pass.

### Full Guided Rerun

- Run three trials each for the four positive tasks, `csv-report-fix`, and `herdr-parallel-no-hc`.
- Use Gemini Helium Medium, the experiment skill, and the guided intake rule. Run one trial at a time.
- Record output reward, the Herdr Gate, and permission flags for each task. Report trigger recall and false triggers.
- Check that all 18 trials finish and meet their task's gate. Require proof of the flag for every parent and every launched agy helper.
- Save the latest report at `results/herdr-auto-intake-k3.md`. Save a copy in the unique job directory with the trial logs.
- Keep the experiment skill local to this repository. The guided rerun does not measure skill-only activation.
