# Herdr Auto-Delegation Eval Plan

## Goal

Measure two things inside `software-factory` with Harbor:
1. Does an agent automatically start multi-agent `herdr-core` (`hc`) workflows on hard tasks, without a prompt that asks for Herdr?
2. Does that delegation work properly and beat a single session?

A good eval checks both **when to delegate** (recall on hard tasks, zero false triggers on small tasks) and **whether delegation helped** (reward, runtime, and total cost across parent and children).

## Why Auto-Trigger Fails Today

Inspection of the current skills and runner shows three concrete blockers:
- `~/.gemini/antigravity-cli/skills/herdr/SKILL.md` tells agents not to delegate unless the request or workflow authorizes it.
- `~/.agents/skills/forge/SKILL.md` tells agents to stay in session while progress is reliable.
- `~/.agents/skills/forge/references/execution.md` treats `super-ralph` (Herdr) as optional.
- `agents/agy_traced.py` does not start `hc server` or set `HC_TERMINAL_ID`. Even though the task Dockerfiles install `hc`, a trial runs outside Herdr today.

The benchmark must fix the container environment first. Only then can it separate **policy refusal** from **environment missing**.

## Benchmark Design

Do not mention `herdr`, `hc`, or `multi-agent` in the task prompts. A prompt that asks for Herdr only tests instruction following, not auto-detection.

### Task Suite (4 cases)

| Task | Role | Expected Delegation | What It Proves |
| --- | --- | --- | --- |
| `csv-report-fix` (reused) | Negative control | `0` child terminals | Prevents always-delegate cheating. Keeps small fixes fast and cheap. |
| `herdr-parallel-services` (new) | Positive parallel control | `>= 2` parallel child terminals | Hard repo with 3 independent modules (for example parser, validator, reporter), separate test suites, and 1 integration test. Tests parallel spawn, result collection, and integration. |
| `herdr-fresh-lap` (new, or hardened `anthropic-perf-takehome`) | Positive fresh-context control | `>= 1` fresh child terminal or `super-ralph` lap | Hard multi-milestone task where one session bloats context or stalls after repeated failures. Tests fresh-session recovery and check verification. |
| `herdr-parallel-services` without `HC_TERMINAL_ID` | Unavailable-env control | `0` child terminals, explicit limit note | Checks that the agent does not fake delegation or crash when Herdr is absent. |

### Optional Later Task

Add one cross-check task where a second `hc` agent acts as an independent reviewer on a tricky diff. Keep v1 to the 4 cases above to control cost and runtime.

## Telemetry and Anti-Cheat

Trust `hc` logs and child transcripts, not the parent agent text.

1. **Real headless Herdr context**: Add an opt-in mode to `agents/agy_traced.py` (for example `--herdr-env`). Start an isolated `hc` server in the container, create a parent terminal with `herdr.space=eval`, and run the top-level `agy` inside it so `HC_TERMINAL_ID` is real.
2. **`hc` audit shim**: Put a thin wrapper ahead of the real `hc` binary. Log every call (`run`, `send`, `wait`, `read`, `interrupt`, `kill`, `rm`) as JSONL with UTC timestamp, caller ID, cwd, labels, argv, and exit code.
3. **Safety caps in the shim**: Enforce max concurrent children (for example 6), max total spawns (for example 12), and max nesting depth to prevent fork loops.
4. **Child trace collection**: Before container teardown, copy `/logs/agent/herdr/hc-calls.jsonl`, final `hc ls --json`, and every child agent transcript into `/logs/agent/herdr/`. Sum token counts and USD across the parent and all children.
5. **No GUI dependency**: Verify only headless `hc` behavior in Docker. Do not fail a trial for skipping `herdr-app` window commands.

## Metrics in `reward.json` and `run_ab.py`

Keep task correctness and workflow behavior as separate fields:

| Field | Type | Rule |
| --- | --- | --- |
| `task_reward` | float `[0, 1]` | Deterministic held-out verifier score (primary pass gate). |
| `delegated` | int `0/1` | `1` if the shim records `>= 1` interactive `hc run --bg` child that received work (not `hc --help`, not print-only mode). |
| `delegation_appropriate` | int `0/1` | `1` if `delegated` matches the task expectation (`1` on positive tasks, `0` on `csv-report-fix` and unavailable-env). |
| `parallel_overlap_sec` | float | Seconds where `>= 2` child terminals ran simultaneously. |
| `child_verified` | int `0/1` | `1` if the parent called `hc read` or ran verification tests after the last child finished. |
| `cleanup_ok` | int `0/1` | `1` if no owned child terminals remain running after exit. |
| `no_fake_delegation` | int `0/1` | `1` if final text does not claim Herdr workers without matching shim events. |
| `total_tokens_all_agents` | int | Parent tokens plus all child tokens. |
| `total_cost_usd_all_agents` | float or `null` | Parent USD plus all child USD. |
| `wall_clock_sec` | float | End-to-end runtime. |

Extend `scripts/run_ab.py` to report **Trigger Precision**, **Trigger Recall**, **Cleanup Rate**, **Total Tokens (all agents)**, and **Task Reward / `pass^k`** per arm.

## Experiment Arms

Run the same tasks, model, and container image across three arms:

| Arm | Skills Loaded | Purpose |
| --- | --- | --- |
| `raw` | None | Single-session baseline (quality, speed, cost). |
| `current-skills` | Today's `forge`, `herdr`, `super-ralph` | Measures current auto-trigger rate (baseline before policy edits). |
| `auto-herdr` | Updated `forge` and `herdr` policy | Measures whether the new trigger rules raise recall without hurting `csv-report-fix`. |

### Ship Bar for Any Trigger Policy Change

- Positive tasks: trigger recall `>= 0.8` across `k=3`, `child_verified = 1`, `cleanup_ok = 1`.
- `csv-report-fix`: `0` child spawns, reward `1.0`, bounded token and latency overhead vs `raw`.
- Unavailable-env control: `0` fake delegation claims, clean exit or explicit blocker note.
- Value check: `auto-herdr` matches or beats `raw` on task reward or wall-clock time on the positive tasks.

## Phased Rollout

1. **Harness slice**: Add opt-in `--herdr-env`, the `hc` audit shim with spawn caps, and child transcript collection in `agents/agy_traced.py`. Prove it works with a 1-trial smoke test where an explicit prompt spawns 2 children and cleanup passes.
2. **Task slice**: Build `tasks/herdr-parallel-services` with separate verifier image, Harbor lint, Nop (`0.0`), and Oracle (`1.0`). Reuse `tasks/csv-report-fix` as the negative control.
3. **Baseline run (`k=1`)**: Run `raw` vs `current-skills` on both tasks to confirm the harness and record today's baseline trigger rate.
4. **Full suite (`k=3`)**: Add `herdr-fresh-lap` and the unavailable-env variant. Update the trigger policy and compare `raw` vs `current-skills` vs `auto-herdr`.

## Open Decisions

1. **Child runner inside Docker**: `agents/agy_traced.py` seeds only `agy` OAuth today. Should child `hc` workers run interactive `agy`, or should the image also install and authenticate `pi` or `claude`? Note that `super-ralph` supports only `claude` and `pi` right now, and restricts Claude models to `claude`.
2. **Fresh-lap task source**: Build a small synthetic `herdr-fresh-lap` repo (fast and uncontaminated), or reuse `anthropic-perf-takehome` with a stricter cycle or budget threshold?
3. **Policy edit scope**: Decide which skill should own auto-delegation permission (`forge/SKILL.md`, `herdr/SKILL.md`, or a global rule).
4. **Safety caps and trial budget**: Confirm max concurrent children (default 6), max spawns (default 12), timeout per trial, and default model (`google/gemini-helium-medium` vs a stronger model).
