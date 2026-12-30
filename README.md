# Software Factory Evals

Measure how [Forge](https://github.com/arjunprakash027/forge) affects a coding agent on the same tasks. Use [Harbor](https://docs.harborframework.com/) to run the agent with and without the workflow skills. Compare the reward, repeatability, runtime, and token use. Use the results to decide whether a Forge change helps on tasks that resemble your work.

## Tasks

| Task | What it measures |
| --- | --- |
| [CSV report fix](tasks/csv-report-fix/README.md) | A small CLI bug fix with a binary reward. Use it to check correctness and workflow overhead. |
| [Anthropic performance take-home](tasks/anthropic-perf-takehome/README.md) | A Python kernel optimization with a continuous reward based on simulated cycles. Incorrect output earns zero. |
| Terminal-Bench 2.0 | `largest-eigenval` and `raman-fitting` provide external checks on numerical tasks. Harbor fetches these from its registry. |

## Check the local tasks

Install Docker and [uv](https://docs.astral.sh/uv/). Start Docker. The commands below use Python 3.13 and Harbor 0.32.0. The Nop and Oracle controls run without model credentials. The images need network access when they build.

```sh
uvx --python 3.13 --from harbor==0.32.0 harbor lint tasks/csv-report-fix tasks/anthropic-perf-takehome

uv run --no-project --python 3.13 --with harbor==0.32.0 python scripts/run_ab.py \
  --controls --task csv-report-fix --task anthropic-perf-takehome \
  --jobs-dir "jobs/controls-$(date +%Y%m%d-%H%M%S)"
```

Nop runs the verifier against the starter code. Oracle applies the reference solution first. Both starter tasks earn zero. See each task README for the expected Oracle result and scoring details.

## Compare Forge with a baseline

Authenticate Antigravity CLI (`agy`) for the model you intend to use. The [A/B runner](scripts/run_ab.py) uses the traced `agy` adapter by default. Its treatment arm loads the following skill directories. Install the skills first and check that each directory contains a `SKILL.md` file.

- Forge at `~/.agents/skills/forge`
- Herdr at `~/.gemini/antigravity-cli/skills/herdr`
- Super-Ralph at `~/.agents/skills/super-ralph`

Install Forge with `npx skills add arjunprakash027/forge --skill forge --agent antigravity-cli --global --yes`. See the [Forge setup guide](https://github.com/arjunprakash027/forge) for its optional integrations.

```sh
mkdir -p jobs

uv run --no-project --python 3.13 --with harbor==0.32.0 python scripts/run_ab.py \
  --ab --task csv-report-fix --k 3 --model google/gemini-helium-medium \
  --out jobs/csv-ab.md
```

Both arms use the same task, agent, model, and trial count. For a Forge-only comparison, run Harbor directly with the same options in both arms and add `--skill "$HOME/.agents/skills/forge"` to the treatment arm.

Check the per-trial results, including whether the treatment agent read `forge/SKILL.md`. Compare rewards and runtime first. Then check token use, tool calls, and failures. Record the Forge revision and use the same model and task settings when comparing revisions. A three-trial run is a quick check. Run more trials before drawing conclusions from small differences.

The [results directory](results/) contains historical summaries. Run logs and raw agent traces stay in the git-ignored `jobs/` directory. The [benchmark plan](BENCHMARK_PLAN.md) describes the initial design decisions.

## Add a task

Follow Harbor's [`create-task` guide](https://github.com/harbor-framework/harbor/blob/main/skills/create-task/SKILL.md). Put the task in `tasks/` with clear instructions, an agent image, a separate verifier image, and an Oracle solution. Transfer candidate files as artifacts and keep reference data in the verifier image. Run lint, Nop, and Oracle before you add the task to the A/B runner.
