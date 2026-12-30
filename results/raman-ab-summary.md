# Software Factory A/B Eval Summary

- Task(s): `raman-fitting`
- Raw job dir: `jobs/raman-smoke/raw-20261230-163532`
- Forge job dir: `jobs/raman-smoke/forge-20261230-163532`
- Generated: `2026-12-30T11:11:51+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 1 | 1/1 | 1.0 | 1.000 | 167.19 | 252352/11413/179420 | 11.0 | 0/1 | - |
| forge | 1 | 0/1 | 0.0 | 0.000 | 208.11 | 428051/18460/344432 | 15.0 | 0/1 | 0/1 (1 untriggered) |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| raw | `raman-fitting__9jZJHr9` | 1.0 | 3/3 | 167.19 | 252352/11413/179420 | 11 | no | - | none |
| forge | `raman-fitting__GZheqMn` | 0.0 | 2/3 | 208.11 | 428051/18460/344432 | 15 | no | UNTRIGGERED | test_2D_Peak |
