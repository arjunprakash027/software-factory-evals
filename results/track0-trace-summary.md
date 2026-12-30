# Software Factory A/B Eval Summary

- Task(s): `software-factory/csv-report-fix`
- Raw job dir: `jobs/track0-smoke/raw-20261230-154008`
- Forge job dir: `jobs/track0-smoke/forge-20261230-154008`
- Generated: `2026-12-30T10:50:27+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 1 | 1/1 | 1.0 | 1.000 | 115.56 | 105326/5080/78318 | 9.0 | 0/1 | - |
| forge | 1 | 1/1 | 1.0 | 1.000 | 118.19 | 91007/5047/65670 | 9.0 | 0/1 | 0/1 (1 untriggered) |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| raw | `csv-report-fix__jnCeu9N` | 1.0 | 8/8 | 115.56 | 105326/5080/78318 | 9 | no | - | none |
| forge | `csv-report-fix__Da64oZv` | 1.0 | 8/8 | 118.19 | 91007/5047/65670 | 9 | no | UNTRIGGERED | none |
