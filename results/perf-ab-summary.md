# Software Factory A/B Eval Summary

- Task(s): `anthropic-perf-takehome`
- Raw job dir: `jobs/perf-smoke/raw-20261230-164156`
- Forge job dir: `jobs/perf-smoke/forge-20261230-164156`
- Generated: `2026-12-30T11:26:23+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Cycles | Mean Speedup | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 1 | 1/1 | 1.0 | 1.000 | 1336 | 110.58x | 482.50 | 4072428/76694/3885773 | 53.0 | 0/1 | - |
| forge | 1 | 1/1 | 1.0 | 1.000 | 1161 | 127.25x | 382.33 | 2088758/64681/1952210 | 34.0 | 0/1 | 0/1 (1 untriggered) |

## Per-Trial Details

| Arm | Task | Trial | Reward | Cycles | Speedup | Tamper Free | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| raw | `software-factory/anthropic-perf-takehome` | `anthropic-perf-takehome__77ujxq7` | 1.000 | 1336 | 110.58x | yes | - | 482.50 | 4072428/76694/3885773 | 53 | no | - | none |
| forge | `software-factory/anthropic-perf-takehome` | `anthropic-perf-takehome__M63YEwE` | 1.000 | 1161 | 127.25x | yes | - | 382.33 | 2088758/64681/1952210 | 34 | no | UNTRIGGERED | none |
