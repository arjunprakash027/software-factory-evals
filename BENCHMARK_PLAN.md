# Software Factory Benchmark Plan (v2)

Goal: Build a small, fast, trustworthy Harbor eval suite to measure whether edits to the `forge` skill improve `agy` (higher score, higher `pass^k` reliability, and no slowdown or regression on simple tasks).

## What Changes Now vs. Later

| Track | Role in Suite | Status |
| --- | --- | --- |
| **Track 0: Traced `agy` Harbor Adapter** | See tool calls, tokens, and whether `forge/SKILL.md` was actually read | Build first |
| **Track 1: `csv-report-fix`** | Tiny regression & overhead control (must stay `1.0` and fast) | Already built |
| **Track 2: `anthropic-perf-takehome`** | Performance optimization (`Frontier` strategy, continuous cycle score) | Build next |
| **Track 3: 2 Terminal-Bench 2.0 Sci Tasks** | Short external sanity check against overfitting | Add via Harbor Hub |
| **Greenfield From-Scratch Task** | End-to-end vertical-slice build check | Deferred (discuss later) |

---

## Track 0: Run `agy` with Full Trace & Token Observability

### Why this comes first
Installed Harbor `0.20.0` runs `agy` in plain-text mode with four blind spots:
1. No tool-call trace (we cannot prove `agy` even read `forge/SKILL.md`).
2. `tokens = null` in `result.json` (we cannot detect skill bloat or token regressions).
3. Default `agy` headless `--print-timeout` is **5 minutes**, which will kill performance-optimization and Terminal-Bench tasks.
4. Harbor `0.20.0` copies skills into legacy `~/.agy/antigravity-cli/skills/` instead of `~/.gemini/antigravity-cli/skills/`, which silently drops skills on external Terminal-Bench Dockerfiles we do not control.

### Exact Design
Add a repo-local Harbor agent subclass `agents/agy_traced.py` (`agents.agy_traced:TracedAntigravityCli`), invoked via `PYTHONPATH=. harbor run -a agents.agy_traced:TracedAntigravityCli`:
- **No edits to global Harbor site-packages.**
- Keeps `AGY_FORCE_AUTH_JSON=1` OAuth token upload and post-run scrubbing from Harbor `0.20.0` (no paid API key required).
- Copies Harbor `--skill` directories directly into `~/.gemini/antigravity-cli/skills/` so external Terminal-Bench containers pick up Forge automatically.
- Invokes `agy` with `--output-format stream-json --print-timeout 24h --add-dir "$PWD"`, writes stdout to `/logs/agent/antigravity-stream.jsonl`, and separates stderr to `/logs/agent/antigravity-cli.err`.
- Collects `$HOME/.gemini/antigravity-cli/brain/*/transcript_full.jsonl` into `/logs/agent/antigravity-cli.trajectory.jsonl` and converts it into ATIF `trajectory.json` (using the same step-transcript parser upstream Harbor uses).
- Populates `n_input_tokens`, `n_output_tokens`, and `n_cache_tokens` from `antigravity-stream.jsonl`.
- Updates `scripts/run_ab.py` summary output to report per arm and per trial: **Reward**, **`pass^k`**, **Seconds**, **Input/Output/Cached Tokens**, **Tool Calls**, and **`forge/SKILL.md` Read (yes/no)** (verified from actual `read_file` / shell tool calls in `trajectory.json`, not text guessing).

### Proof it works
Run 1 `raw` + 1 `forge` trial on `csv-report-fix` and confirm:
- `trajectory.json` exists with non-empty tool calls.
- Token counts are populated (`> 0`).
- `forge/SKILL.md` read = `yes` on the Forge trial and `no` on the raw trial.

---

## Track 1: Regression Control (`csv-report-fix`)

Keep `tasks/csv-report-fix` unchanged as the fast regression gate.
- Purpose: Detect SkillsBench-style **negative deltas** whenever `forge` is edited (slower runtime, excessive tokens, or over-engineering on a tiny fix).
- Acceptance bar for any Forge change: `pass^k = 1.0` and bounded token/time overhead vs. `raw`.

---

## Track 2: Performance Optimization (`anthropic-perf-takehome`)

Wrap `anthropics/original_performance_takehome` as `tasks/anthropic-perf-takehome`:
- **Why it fits Forge**: Pure Python stdlib VLIW SIMD simulator (`problem.py`, zero GPU, deterministic simulated cycle counter). Directly exercises Forge's **Frontier** workflow: establish baseline -> form hypothesis -> optimize -> verify bit-exact correctness -> repeat.
- **Pinned & reproducible**: Pin an exact upstream commit SHA (or vendor the clean snapshot at that SHA) inside the task environment.
- **Anti-cheat verifier**: `/tests/test.sh` evaluates `/app/perf_takehome.py` against clean read-only copies of `problem.py` and `tests/submission_tests.py` stored in `/tests/`, and fails if unrelated files or tests were modified. Also evaluate integrating skylos to detect modified/tampered tests.
- **Continuous scoring**: Baseline is `147,734` cycles. Write both `cycles` and a continuous `score` in `[0.0, 1.0]` to `/logs/verifier/reward.json` (and scalar reward to `/logs/verifier/reward.txt`):
  - Incorrect output -> `0.0` immediately.
  - Correct output -> smooth log-scale score from `147,734` cycles (`0.0`) to `1,500` cycles (`1.0`), plus raw `cycles` reported in the summary table so any speedup shows an exact A/B delta.
- **Known caveat**: The repo became public in Jan 2026, so frontier models may recognize general optimization techniques. Even so, hitting low cycle counts under a strict time budget still separates disciplined iterative optimization from one-shot edits.
- **Controls**:
  - `nop` control must run, pass correctness at `147,734` cycles, and score `0.0`.
  - `oracle` control must apply a verified reference optimization, pass correctness, and score cleanly above `0.0` (e.g., `> 0.5`).

---

## Track 3: External Sanity Check (Terminal-Bench 2.0 Scientific Computing)

Run a fixed, tiny slice (**2 tasks**) straight from `terminal-bench@2.0` via Harbor (`harbor run -d terminal-bench@2.0 -i <task>`) using `agents.agy_traced:TracedAntigravityCli`:
- **Why**: Zero task maintenance, independent test suites, checks that Forge improvements generalize outside our own custom tasks.
- **Shortlist from `terminal-bench@2.0` (verified in Harbor registry)**:
  1. `modernize-scientific-stack` (Medium) — migrate a legacy Python 2.7 climate pipeline to Python 3 (`pandas`/`pathlib`) with exact outputs.
  2. `adaptive-rejection-sampler` (Medium) — implement Gilks (1992) adaptive rejection sampling in R with log-concavity checks and distribution tests.
  3. `largest-eigenval` — compact numerical eigenvalue computing task.
  4. `raman-fitting` — scientific peak/curve fitting pipeline.
- **Pre-flight check**: Before locking the 2 chosen tasks into `scripts/run_ab.py`, run `oracle` on each inside Docker on this Mac to verify ARM64 build speed and clean pass.

---

## Decisions Locked (Plannotator Review)

- **Default A/B model**: `google/gemini-helium-medium` (`helium medium`).
- **`anthropic-perf-takehome` time limit**: `15 minutes` per trial.
- **Terminal-Bench 2.0 scientific tasks (2)**: `largest-eigenval`, `raman-fitting`.
- **Staging**: Track 0 first -> inspect real trace output together -> then build Track 2 and Track 3.
- **Track 2 anti-cheat note**: Explore integrating `skylos` alongside read-only verifier copies to detect test tampering.
