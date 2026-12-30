# Software Factory A/B Eval Summary

- Task(s): `software-factory/anthropic-perf-takehome`
- Raw job dir: `jobs/perf-smoke/raw-20261230-164156`
- Forge job dir: `jobs/forge-fix-verify-perf/forge-20261230-173501`
- Generated: `2026-12-30T12:10:51+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Cycles | Mean Speedup | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 1 | 1/1 | 1.0 | 1.000 | 1336 | 110.58x | 482.50 | 4072428/76694/3885773 | 53.0 | 0/1 | - |
| forge | 1 | 1/1 | 1.0 | 1.000 | 1334 | 110.75x | 347.49 | 1891073/51750/1768321 | 41.0 | 1/1 | 1/1 |

## Per-Trial Details

| Arm | Task | Trial | Reward | Cycles | Speedup | Tamper Free | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| raw | `software-factory/anthropic-perf-takehome` | `anthropic-perf-takehome__77ujxq7` | 1.000 | 1336 | 110.58x | yes | - | 482.50 | 4072428/76694/3885773 | 53 | no | - | none |
| forge | `software-factory/anthropic-perf-takehome` | `anthropic-perf-takehome__7gg9XvY` | 1.000 | 1334 | 110.75x | yes | - | 347.49 | 1891073/51750/1768321 | 41 | yes | PASS | none |
