# Software Factory A/B Eval Summary

- Task(s): `largest-eigenval`
- Raw job dir: `jobs/tb2-smoke/raw-20261230-155428/largest-eigenval`
- Forge job dir: `jobs/tb2-smoke/forge-20261230-155428/largest-eigenval`
- Generated: `2026-12-30T11:05:29+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 1 | 1/1 | 1.0 | 1.000 | 249.72 | 312271/23451/254074 | 14.0 | 0/1 | - |
| forge | 1 | 1/1 | 1.0 | 1.000 | 248.86 | 474542/29584/403342 | 21.0 | 0/1 | 0/1 (1 untriggered) |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| raw | `largest-eigenval__uxoAixA` | 1.0 | 3/3 | 249.72 | 312271/23451/254074 | 14 | no | - | none |
| forge | `largest-eigenval__Zm8fEXM` | 1.0 | 3/3 | 248.86 | 474542/29584/403342 | 21 | no | UNTRIGGERED | none |
