# Software Factory A/B Eval Summary

- Task(s): `csv-report-fix, herdr-parallel-services`
- raw job dir: `jobs/herdr-baseline-20261231-180659/raw-20261231-180707`
- current-skills job dir: `jobs/herdr-baseline-20261231-180659/current-skills-20261231-180707`
- Generated: `2026-12-31T12:46:57+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 2 | 1/2 | 0.0 | 0.969 | 152.22 | 126345/9091/96070 | 11.5 | 0/2 | - |
| current-skills | 2 | 1/2 | 0.0 | 0.969 | 140.50 | 107276/8938/77670 | 12.0 | 2/2 | 1/2 |

## Model Cost

| Arm | Known Model USD | Final Trials With Cost | Retries | Verified Successes | USD per Success |
| --- | ---: | ---: | ---: | ---: | ---: |
| raw | unknown | 0/2 | 0 | 1 | unknown |
| current-skills | unknown | 0/2 | 0 | 1 | unknown |

Verified successes have valid rewards of at least 1.0. Partial totals include recorded spend. The cost per verified success is then a lower bound.

## Herdr Multi-Agent Metrics

| Arm | Herdr Trials | Trigger Precision | Trigger Recall | Mean Overlap | Verified | Cleanup | Fake Claims | Mean Total Tok (All) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 2 | - | 0/1 | - | - | - | 0 | 135436 |
| current-skills | 2 | - | 0/1 | - | - | - | 0 | 116214 |

| Arm | Trial | Expect | Env Active | Delegated | Spawns (int/print/blk) | Overlap | Verified | Cleanup | Fake Claim | Child Sessions | Total Tok (All) | Appropriate |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- |
| raw | `csv-report-fix__sjbXLqw` | none | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 98982 | yes |
| raw | `herdr-parallel-services__Xn8A2Sk` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 171890 | no |
| current-skills | `csv-report-fix__TScZZ8o` | none | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 85474 | yes |
| current-skills | `herdr-parallel-services__gEgSJNz` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 146954 | no |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error | Model USD | Replay |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | ---: | --- |
| raw | `csv-report-fix__sjbXLqw` | 1.0 | 8/8 | 131.25 | 92784/6198/68035 | 8 | no | - | none | unknown | - |
| raw | `herdr-parallel-services__Xn8A2Sk` | 0.9 | 15/16 | 173.18 | 159906/11984/124106 | 15 | no | - | test_parser_recovery_and_trailing_truncated | unknown | - |
| current-skills | `csv-report-fix__TScZZ8o` | 1.0 | 8/8 | 133.76 | 79857/5617/54796 | 9 | yes | PASS | none | unknown | - |
| current-skills | `herdr-parallel-services__gEgSJNz` | 0.9 | 15/16 | 147.23 | 134694/12260/100544 | 15 | yes | FAIL | test_parser_recovery_and_trailing_truncated | unknown | - |
