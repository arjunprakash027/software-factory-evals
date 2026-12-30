# Software Factory A/B Eval Summary

- Task(s): `largest-eigenval`
- Raw job dir: `jobs/tb2-smoke/raw-20261230-155428/largest-eigenval`
- Forge job dir: `jobs/forge-fix-verify-eigen/forge-20261230-172520`
- Generated: `2026-12-30T11:59:45+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 1 | 1/1 | 1.0 | 1.000 | 249.72 | 312271/23451/254074 | 14.0 | 0/1 | - |
| forge | 1 | 1/1 | 1.0 | 1.000 | 263.14 | 391954/23807/315792 | 16.0 | 1/1 | 1/1 |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| raw | `largest-eigenval__uxoAixA` | 1.0 | 3/3 | 249.72 | 312271/23451/254074 | 14 | no | - | none |
| forge | `largest-eigenval__ySKQiuj` | 1.0 | 3/3 | 263.14 | 391954/23807/315792 | 16 | yes | PASS | none |
