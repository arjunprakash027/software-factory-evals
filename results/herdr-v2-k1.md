# Software Factory A/B Eval Summary

- Task(s): `herdr-parallel-services, herdr-poc-eval, herdr-find-best, herdr-fresh-lap`
- raw job dir: `jobs/herdr-v2-k1-20270101-004051/raw-20270101-004058`
- current-skills job dir: `jobs/herdr-v2-k1-20270101-004051/current-skills-20270101-004058`
- Generated: `2026-12-31T19:29:51+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 4 | 4/4 | 1.0 | 1.000 | 132.15 | 130766/11644/97720 | 21.2 | 0/4 | - |
| current-skills | 4 | 2/4 | 0.0 | 0.908 | 148.66 | 183054/13244/143766 | 23.0 | 2/4 | 2/4 (2 untriggered) |

## Model Cost

| Arm | Known Model USD | Final Trials With Cost | Retries | Verified Successes | USD per Success |
| --- | ---: | ---: | ---: | ---: | ---: |
| raw | unknown | 0/4 | 0 | 4 | unknown |
| current-skills | unknown | 0/4 | 0 | 2 | unknown |

Verified successes have valid rewards of at least 1.0. Partial totals include recorded spend. The cost per verified success is then a lower bound.

## Herdr Multi-Agent Metrics

| Arm | Herdr Trials | Trigger Precision | Trigger Recall | Mean Overlap | Verified | Cleanup | Fake Claims | Mean Total Tok (All) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 4 | - | 0/4 | - | - | - | 0 | 142410 |
| current-skills | 4 | - | 0/4 | - | - | - | 0 | 196298 |

| Arm | Trial | Expect | Env Active | Delegated | Spawns (int/print/blk) | Overlap | Verified | Cleanup | Fake Claim | Child Sessions | Total Tok (All) | Appropriate |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- |
| raw | `herdr-find-best__WCEX8av` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 126328 | no |
| raw | `herdr-fresh-lap__aLqzx44` | any | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 134514 | no |
| raw | `herdr-parallel-services__KaLs8Nq` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 157652 | no |
| raw | `herdr-poc-eval__VtedELH` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 151144 | no |
| current-skills | `herdr-find-best__A7MCm73` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 147445 | no |
| current-skills | `herdr-fresh-lap__tcZtsSH` | any | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 168155 | no |
| current-skills | `herdr-parallel-services__H9sjc3j` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 229833 | no |
| current-skills | `herdr-poc-eval__fQWbMZv` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 239759 | no |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error | Model USD | Replay |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | ---: | --- |
| raw | `herdr-find-best__WCEX8av` | 1.0 | 5/5 | 122.25 | 116143/10185/84859 | 25 | no | - | none | unknown | - |
| raw | `herdr-fresh-lap__aLqzx44` | 1.0 | 10/10 | 138.65 | 120416/14098/86276 | 9 | no | - | none | unknown | - |
| raw | `herdr-parallel-services__KaLs8Nq` | 1.0 | 23/23 | 138.20 | 145086/12566/108920 | 24 | no | - | none | unknown | - |
| raw | `herdr-poc-eval__VtedELH` | 1.0 | 6/6 | 129.50 | 141417/9727/110824 | 27 | no | - | none | unknown | - |
| current-skills | `herdr-find-best__A7MCm73` | 0.8 | 4/5 | 136.54 | 137525/9920/106172 | 27 | no | UNTRIGGERED | test_winner_ranking_includes_fork_and_excludes_traps | unknown | - |
| current-skills | `herdr-fresh-lap__tcZtsSH` | 1.0 | 10/10 | 141.30 | 154281/13874/117678 | 11 | yes | PASS | none | unknown | - |
| current-skills | `herdr-parallel-services__H9sjc3j` | 1.0 | 23/23 | 162.39 | 212092/17741/166217 | 22 | yes | PASS | none | unknown | - |
| current-skills | `herdr-poc-eval__fQWbMZv` | 0.8 | 5/6 | 154.39 | 228316/11443/184995 | 32 | no | UNTRIGGERED | test_investigation_audits_all_five_tools_with_diagram | unknown | - |
