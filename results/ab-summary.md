# Software Factory A/B Eval Summary

- Task: `software-factory/csv-report-fix`
- Raw job dir: `/Users/arjunprakashrao/Drive/projects/evals/software-factory/jobs/raw-20261230-004153`
- Forge job dir: `/Users/arjunprakashrao/Drive/projects/evals/software-factory/jobs/forge-20261230-004153`
- Generated: `2026-12-29T19:22:45+00:00`

## Arm Comparison

| Arm | Trials | Passed | Mean Reward | Mean Sec | Mean Tokens | Skill Mentioned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 3 | 3/3 | 1.000 | 114.27 | - | 0/3 |
| forge | 3 | 2/2 | 1.000 | 101.09 | - | 0/3 |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | Tokens | Skill Mentioned | Failures / Error |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| raw | `csv-report-fix__6jPU3sU` | 1.0 | 8/8 | 107.77 | - | no | none |
| raw | `csv-report-fix__aZaZZWz` | 1.0 | 8/8 | 119.07 | - | no | none |
| raw | `csv-report-fix__fmrH7zK` | 1.0 | 8/8 | 115.98 | - | no | none |
| forge | `csv-report-fix__HqoRakx` | 1.0 | 8/8 | 117.28 | - | no | none |
| forge | `csv-report-fix__Pc9N46v` | 1.0 | 8/8 | 114.79 | - | no | none |
| forge | `csv-report-fix__eG85C8v` | - | - | 71.21 | - | no | NonZeroAgentExitCodeError |

## Findings & Caveats

- **Task #1 hit a ceiling effect**: `raw` passed **3/3** (mean 114.27s) and `forge` passed **2/2 completed** (mean 116.04s excluding the infra crash). Because `instruction.md` enumerated all 4 requirements explicitly, `gemini-4-neon-low` handled it cleanly without needing Forge. Task #2 should target real failure modes (ambiguous specs, multi-file regressions, interrupted resume, or retry-loop recovery).
- **1 Forge trial (`csv-report-fix__eG85C8v`) was an OrbStack infra failure, not a model failure**: `trial.log` / `exception_info` recorded `Error response from daemon: handle request: read response: unexpected EOF` and `docker compose down` reported `/Users/arjunprakashrao/.orbstack/run/docker.sock: no such file or directory`.
- **Harbor `0.20.0` `antigravity-cli` observability gap**: Harbor invokes `agy --prompt=...` in plain-text mode, so `antigravity-cli.txt` stores only the final response (no tool trace to confirm whether `SKILL.md` was actually read), token/cost fields are `null`, and trajectory lookup checks the legacy `~/.agy/antigravity-cli/tmp/session-*.jsonl` path instead of the Go CLI's transcript location.
- **Native `herdr-core` works in Docker**: `hc 0.1.23` (`linux/aarch64`) installed, ran `hc server start`, created `eval-root`, and labeled `herdr.space=eval` cleanly.

