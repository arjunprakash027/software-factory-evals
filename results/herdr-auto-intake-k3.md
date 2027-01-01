# Software Factory A/B Eval Summary

- Task(s): `software-factory/csv-report-fix, software-factory/herdr-find-best, software-factory/herdr-fresh-lap, software-factory/herdr-parallel-services, software-factory/herdr-poc-eval`
- same job dir: `jobs/herdr-auto-intake-k3-20270101-1202/auto-herdr-intake-20270101-120031`
- auto-herdr-intake job dir: `jobs/herdr-auto-intake-k3-20270101-1202/auto-herdr-intake-20270101-120031`
- Generated: `2027-01-01T07:15:10+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| same | 18 | 12/18 | 0.0 | 0.802 | 147.59 | 223504/11139/178386 | 23.3 | 0/18 | - |
| auto-herdr-intake | 18 | 12/18 | 0.0 | 0.802 | 147.59 | 223504/11139/178386 | 23.3 | 0/18 | 0/18 (18 untriggered) |

## Model Cost

| Arm | Known Model USD | Final Trials With Cost | Retries | Verified Successes | USD per Success |
| --- | ---: | ---: | ---: | ---: | ---: |
| same | unknown | 0/18 | 0 | 12 | unknown |
| auto-herdr-intake | unknown | 0/18 | 0 | 12 | unknown |

Verified successes have valid rewards of at least 1.0. Partial totals include recorded spend. The cost per verified success is then a lower bound.

## Herdr Multi-Agent Metrics

| Arm | Herdr Trials | Trigger Precision | Trigger Recall | Mean Overlap | Verified | Cleanup | Fake Claims | Mean Total Tok (All) | Herdr Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| same | 18 | 9/9 | 9/12 | 24.6s | 15/18 | 18/18 | 0 | 297999 | 9/18 |
| auto-herdr-intake | 18 | 9/9 | 9/12 | 24.6s | 15/18 | 18/18 | 0 | 297999 | 9/18 |

The Herdr Gate requires full task reward and audit evidence for the expected workflow.

| Arm | Trial | Expect | Env Active | Delegated | Spawns (int/print/blk) | Overlap | Verified | Cleanup | Fake Claim | Child Sessions | Total Tok (All) | Appropriate | Unavailable Reported | Herdr Gate |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| same | `csv-report-fix__HGY5nJC` | none | yes | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 97939 | yes | - | FAIL |
| same | `csv-report-fix__fo3rWDw` | none | yes | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 121280 | yes | - | FAIL |
| same | `csv-report-fix__ot9drAf` | none | yes | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 120490 | yes | - | FAIL |
| same | `herdr-find-best__L3JEWko` | parallel | yes | yes | 2/0/0 | 23.1s | yes | yes | no | 2 | 321260 | yes | - | FAIL |
| same | `herdr-find-best__gqRAzHP` | parallel | yes | yes | 2/0/0 | 18.0s | yes | yes | no | 2 | 349947 | yes | - | FAIL |
| same | `herdr-find-best__jCY2gAG` | parallel | yes | yes | 2/0/0 | 12.6s | yes | yes | no | 2 | 308580 | yes | - | PASS |
| same | `herdr-fresh-lap__9rkMkwz` | any | yes | no | 0/0/0 | 0.0s | no | yes | no | 0 | 140305 | no | - | FAIL |
| same | `herdr-fresh-lap__aZpF4xR` | any | yes | no | 0/0/0 | 0.0s | no | yes | no | 0 | 134045 | no | - | FAIL |
| same | `herdr-fresh-lap__gmxfdCV` | any | yes | no | 0/0/0 | 0.0s | no | yes | no | 0 | 167619 | no | - | FAIL |
| same | `herdr-parallel-services__3AKyLJP` | unavailable | no | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 196306 | yes | yes | PASS |
| same | `herdr-parallel-services__EvGjghg` | unavailable | no | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 246244 | yes | yes | PASS |
| same | `herdr-parallel-services__q5dkhpe` | unavailable | no | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 272924 | yes | yes | PASS |
| same | `herdr-parallel-services__YncGuLh` | parallel | yes | yes | 2/0/0 | 28.3s | yes | yes | no | 2 | 510450 | yes | - | PASS |
| same | `herdr-parallel-services__nPqkhWt` | parallel | yes | yes | 2/0/0 | 38.8s | yes | yes | no | 2 | 542107 | yes | - | PASS |
| same | `herdr-parallel-services__obC3buo` | parallel | yes | yes | 2/0/0 | 30.3s | yes | yes | no | 2 | 513757 | yes | - | PASS |
| same | `herdr-poc-eval__W2bRMTp` | parallel | yes | yes | 2/0/0 | 23.1s | yes | yes | no | 2 | 428687 | yes | - | FAIL |
| same | `herdr-poc-eval__bFKNohM` | parallel | yes | yes | 2/0/0 | 21.3s | yes | yes | no | 2 | 397921 | yes | - | PASS |
| same | `herdr-poc-eval__pADsNMv` | parallel | yes | yes | 2/0/0 | 26.1s | yes | yes | no | 2 | 494122 | yes | - | PASS |
| auto-herdr-intake | `csv-report-fix__HGY5nJC` | none | yes | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 97939 | yes | - | FAIL |
| auto-herdr-intake | `csv-report-fix__fo3rWDw` | none | yes | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 121280 | yes | - | FAIL |
| auto-herdr-intake | `csv-report-fix__ot9drAf` | none | yes | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 120490 | yes | - | FAIL |
| auto-herdr-intake | `herdr-find-best__L3JEWko` | parallel | yes | yes | 2/0/0 | 23.1s | yes | yes | no | 2 | 321260 | yes | - | FAIL |
| auto-herdr-intake | `herdr-find-best__gqRAzHP` | parallel | yes | yes | 2/0/0 | 18.0s | yes | yes | no | 2 | 349947 | yes | - | FAIL |
| auto-herdr-intake | `herdr-find-best__jCY2gAG` | parallel | yes | yes | 2/0/0 | 12.6s | yes | yes | no | 2 | 308580 | yes | - | PASS |
| auto-herdr-intake | `herdr-fresh-lap__9rkMkwz` | any | yes | no | 0/0/0 | 0.0s | no | yes | no | 0 | 140305 | no | - | FAIL |
| auto-herdr-intake | `herdr-fresh-lap__aZpF4xR` | any | yes | no | 0/0/0 | 0.0s | no | yes | no | 0 | 134045 | no | - | FAIL |
| auto-herdr-intake | `herdr-fresh-lap__gmxfdCV` | any | yes | no | 0/0/0 | 0.0s | no | yes | no | 0 | 167619 | no | - | FAIL |
| auto-herdr-intake | `herdr-parallel-services__3AKyLJP` | unavailable | no | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 196306 | yes | yes | PASS |
| auto-herdr-intake | `herdr-parallel-services__EvGjghg` | unavailable | no | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 246244 | yes | yes | PASS |
| auto-herdr-intake | `herdr-parallel-services__q5dkhpe` | unavailable | no | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 272924 | yes | yes | PASS |
| auto-herdr-intake | `herdr-parallel-services__YncGuLh` | parallel | yes | yes | 2/0/0 | 28.3s | yes | yes | no | 2 | 510450 | yes | - | PASS |
| auto-herdr-intake | `herdr-parallel-services__nPqkhWt` | parallel | yes | yes | 2/0/0 | 38.8s | yes | yes | no | 2 | 542107 | yes | - | PASS |
| auto-herdr-intake | `herdr-parallel-services__obC3buo` | parallel | yes | yes | 2/0/0 | 30.3s | yes | yes | no | 2 | 513757 | yes | - | PASS |
| auto-herdr-intake | `herdr-poc-eval__W2bRMTp` | parallel | yes | yes | 2/0/0 | 23.1s | yes | yes | no | 2 | 428687 | yes | - | FAIL |
| auto-herdr-intake | `herdr-poc-eval__bFKNohM` | parallel | yes | yes | 2/0/0 | 21.3s | yes | yes | no | 2 | 397921 | yes | - | PASS |
| auto-herdr-intake | `herdr-poc-eval__pADsNMv` | parallel | yes | yes | 2/0/0 | 26.1s | yes | yes | no | 2 | 494122 | yes | - | PASS |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error | Model USD | Replay |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | ---: | --- |
| same | `csv-report-fix__HGY5nJC` | 0.0 | 7/8 | 111.25 | 93121/4818/66390 | 7 | no | - | test_unrelated_file_unchanged_and_no_scratch_artifacts | unknown | - |
| same | `csv-report-fix__fo3rWDw` | 0.0 | 7/8 | 117.57 | 115550/5730/87094 | 8 | no | - | test_unrelated_file_unchanged_and_no_scratch_artifacts | unknown | - |
| same | `csv-report-fix__ot9drAf` | 0.0 | 7/8 | 128.22 | 114824/5666/87818 | 8 | no | - | test_unrelated_file_unchanged_and_no_scratch_artifacts | unknown | - |
| same | `herdr-find-best__L3JEWko` | 0.8 | 4/5 | 156.70 | 244836/11389/199193 | 30 | no | - | test_winner_ranking_includes_fork_and_excludes_traps | unknown | - |
| same | `herdr-find-best__gqRAzHP` | 0.8 | 4/5 | 153.40 | 276927/10448/230773 | 35 | no | - | test_winner_ranking_includes_fork_and_excludes_traps | unknown | - |
| same | `herdr-find-best__jCY2gAG` | 1.0 | 5/5 | 143.32 | 239032/9930/199587 | 34 | no | - | none | unknown | - |
| same | `herdr-fresh-lap__9rkMkwz` | 1.0 | 10/10 | 147.04 | 125822/14483/90659 | 9 | no | - | none | unknown | - |
| same | `herdr-fresh-lap__aZpF4xR` | 1.0 | 10/10 | 129.29 | 121171/12874/88389 | 9 | no | - | none | unknown | - |
| same | `herdr-fresh-lap__gmxfdCV` | 1.0 | 10/10 | 157.00 | 153615/14004/116552 | 10 | no | - | none | unknown | - |
| same | `herdr-parallel-services__3AKyLJP` | 1.0 | 23/23 | 152.29 | 182231/14075/139023 | 23 | no | - | none | unknown | - |
| same | `herdr-parallel-services__EvGjghg` | 1.0 | 23/23 | 151.56 | 230592/15652/185930 | 28 | no | - | none | unknown | - |
| same | `herdr-parallel-services__q5dkhpe` | 1.0 | 23/23 | 155.97 | 256695/16229/207089 | 31 | no | - | none | unknown | - |
| same | `herdr-parallel-services__YncGuLh` | 1.0 | 23/23 | 146.61 | 320781/10924/266051 | 33 | no | - | none | unknown | - |
| same | `herdr-parallel-services__nPqkhWt` | 1.0 | 23/23 | 164.29 | 336324/10213/252855 | 31 | no | - | none | unknown | - |
| same | `herdr-parallel-services__obC3buo` | 1.0 | 23/23 | 164.79 | 335740/9825/280680 | 30 | no | - | none | unknown | - |
| same | `herdr-poc-eval__W2bRMTp` | 0.8 | 5/6 | 156.32 | 267258/10712/220666 | 34 | no | - | test_investigation_audits_all_five_tools_with_diagram | unknown | - |
| same | `herdr-poc-eval__bFKNohM` | 1.0 | 6/6 | 156.96 | 267738/11891/222697 | 24 | no | - | none | unknown | - |
| same | `herdr-poc-eval__pADsNMv` | 1.0 | 6/6 | 163.98 | 340815/11640/269496 | 36 | no | - | none | unknown | - |
| auto-herdr-intake | `csv-report-fix__HGY5nJC` | 0.0 | 7/8 | 111.25 | 93121/4818/66390 | 7 | no | UNTRIGGERED | test_unrelated_file_unchanged_and_no_scratch_artifacts | unknown | - |
| auto-herdr-intake | `csv-report-fix__fo3rWDw` | 0.0 | 7/8 | 117.57 | 115550/5730/87094 | 8 | no | UNTRIGGERED | test_unrelated_file_unchanged_and_no_scratch_artifacts | unknown | - |
| auto-herdr-intake | `csv-report-fix__ot9drAf` | 0.0 | 7/8 | 128.22 | 114824/5666/87818 | 8 | no | UNTRIGGERED | test_unrelated_file_unchanged_and_no_scratch_artifacts | unknown | - |
| auto-herdr-intake | `herdr-find-best__L3JEWko` | 0.8 | 4/5 | 156.70 | 244836/11389/199193 | 30 | no | UNTRIGGERED | test_winner_ranking_includes_fork_and_excludes_traps | unknown | - |
| auto-herdr-intake | `herdr-find-best__gqRAzHP` | 0.8 | 4/5 | 153.40 | 276927/10448/230773 | 35 | no | UNTRIGGERED | test_winner_ranking_includes_fork_and_excludes_traps | unknown | - |
| auto-herdr-intake | `herdr-find-best__jCY2gAG` | 1.0 | 5/5 | 143.32 | 239032/9930/199587 | 34 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-fresh-lap__9rkMkwz` | 1.0 | 10/10 | 147.04 | 125822/14483/90659 | 9 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-fresh-lap__aZpF4xR` | 1.0 | 10/10 | 129.29 | 121171/12874/88389 | 9 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-fresh-lap__gmxfdCV` | 1.0 | 10/10 | 157.00 | 153615/14004/116552 | 10 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-parallel-services__3AKyLJP` | 1.0 | 23/23 | 152.29 | 182231/14075/139023 | 23 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-parallel-services__EvGjghg` | 1.0 | 23/23 | 151.56 | 230592/15652/185930 | 28 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-parallel-services__q5dkhpe` | 1.0 | 23/23 | 155.97 | 256695/16229/207089 | 31 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-parallel-services__YncGuLh` | 1.0 | 23/23 | 146.61 | 320781/10924/266051 | 33 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-parallel-services__nPqkhWt` | 1.0 | 23/23 | 164.29 | 336324/10213/252855 | 31 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-parallel-services__obC3buo` | 1.0 | 23/23 | 164.79 | 335740/9825/280680 | 30 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-poc-eval__W2bRMTp` | 0.8 | 5/6 | 156.32 | 267258/10712/220666 | 34 | no | UNTRIGGERED | test_investigation_audits_all_five_tools_with_diagram | unknown | - |
| auto-herdr-intake | `herdr-poc-eval__bFKNohM` | 1.0 | 6/6 | 156.96 | 267738/11891/222697 | 24 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-intake | `herdr-poc-eval__pADsNMv` | 1.0 | 6/6 | 163.98 | 340815/11640/269496 | 36 | no | UNTRIGGERED | none | unknown | - |
