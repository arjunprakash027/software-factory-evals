# Software Factory A/B Eval Summary

- Task(s): `software-factory/csv-report-fix`
- Raw job dir: `jobs/track0-smoke/raw-20261230-154008`
- Forge job dir: `jobs/forge-fix-iter2-csv/forge-20261230-174731`
- Generated: `2026-12-30T12:19:27+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 1 | 1/1 | 1.0 | 1.000 | 115.56 | 105326/5080/78318 | 9.0 | 0/1 | - |
| forge | 1 | 1/1 | 1.0 | 1.000 | 114.45 | 112498/5966/85192 | 10.0 | 1/1 | 1/1 |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| raw | `csv-report-fix__jnCeu9N` | 1.0 | 8/8 | 115.56 | 105326/5080/78318 | 9 | no | - | none |
| forge | `csv-report-fix__Yxfu72S` | 1.0 | 8/8 | 114.45 | 112498/5966/85192 | 10 | yes | PASS | none |
