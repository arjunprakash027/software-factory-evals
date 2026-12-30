# Software Factory A/B Eval Summary

- Task(s): `raman-fitting`
- Raw job dir: `jobs/raman-smoke/raw-20261230-163532`
- Forge job dir: `jobs/forge-fix-iter2-raman/forge-20261230-174221`
- Generated: `2026-12-30T12:17:31+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 1 | 1/1 | 1.0 | 1.000 | 167.19 | 252352/11413/179420 | 11.0 | 0/1 | - |
| forge | 1 | 0/1 | 0.0 | 0.000 | 308.52 | 282837/12824/238077 | 12.0 | 1/1 | 0/1 |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| raw | `raman-fitting__9jZJHr9` | 1.0 | 3/3 | 167.19 | 252352/11413/179420 | 11 | no | - | none |
| forge | `raman-fitting__X9EcNJ8` | 0.0 | 2/3 | 308.52 | 282837/12824/238077 | 12 | yes | FAIL | test_2D_Peak |
