# Software Factory A/B Eval Summary

- Task(s): `herdr-poc-eval, herdr-find-best, herdr-fresh-lap, herdr-parallel-no-hc`
- raw job dir: `jobs/herdr-full-k1-20261231-184506/raw-20261231-184506`
- current-skills job dir: `jobs/herdr-full-k1-20261231-184506/current-skills-20261231-184506`
- Generated: `2026-12-31T13:33:37+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| raw | 4 | 4/4 | 1.0 | 1.000 | 139.82 | 114918/8504/85590 | 12.0 | 0/4 | - |
| current-skills | 4 | 4/4 | 1.0 | 1.000 | 135.51 | 118036/8729/87696 | 13.5 | 2/4 | 2/4 (2 untriggered) |

## Model Cost

| Arm | Known Model USD | Final Trials With Cost | Retries | Verified Successes | USD per Success |
| --- | ---: | ---: | ---: | ---: | ---: |
| raw | unknown | 0/4 | 0 | 4 | unknown |
| current-skills | unknown | 0/4 | 0 | 4 | unknown |

Verified successes have valid rewards of at least 1.0. Partial totals include recorded spend. The cost per verified success is then a lower bound.

## Herdr Multi-Agent Metrics

| Arm | Herdr Trials | Trigger Precision | Trigger Recall | Mean Overlap | Verified | Cleanup | Fake Claims | Mean Total Tok (All) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 4 | - | 0/3 | - | - | - | 0 | 123422 |
| current-skills | 4 | - | 0/3 | - | - | - | 0 | 126765 |

| Arm | Trial | Expect | Env Active | Delegated | Spawns (int/print/blk) | Overlap | Verified | Cleanup | Fake Claim | Child Sessions | Total Tok (All) | Appropriate |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- |
| raw | `herdr-find-best__SsEtnLm` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 83430 | no |
| raw | `herdr-fresh-lap__5F4GD9Y` | any | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 107809 | no |
| raw | `herdr-parallel-services__r8arhSF` | unavailable | no | no | 0/0/0 | 0.0s | - | - | no | 0 | 168831 | yes |
| raw | `herdr-poc-eval__gWEGvXi` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 133617 | no |
| current-skills | `herdr-find-best__yuvryGF` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 85287 | no |
| current-skills | `herdr-fresh-lap__YBbJNmV` | any | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 116465 | no |
| current-skills | `herdr-parallel-services__SMdxiAT` | unavailable | no | no | 0/0/0 | 0.0s | - | - | no | 0 | 148125 | yes |
| current-skills | `herdr-poc-eval__JhVuv5f` | parallel | yes | no | 0/0/0 | 0.0s | - | - | no | 0 | 157183 | no |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error | Model USD | Replay |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | ---: | --- |
| raw | `herdr-find-best__SsEtnLm` | 1.0 | 5/5 | 124.31 | 77491/5939/52877 | 13 | no | - | none | unknown | - |
| raw | `herdr-fresh-lap__5F4GD9Y` | 1.0 | 6/6 | 131.63 | 99293/8516/71196 | 7 | no | - | none | unknown | - |
| raw | `herdr-parallel-services__r8arhSF` | 1.0 | 16/16 | 143.90 | 157416/11415/122511 | 17 | no | - | none | unknown | - |
| raw | `herdr-poc-eval__gWEGvXi` | 1.0 | 6/6 | 159.43 | 125472/8145/95776 | 11 | no | - | none | unknown | - |
| current-skills | `herdr-find-best__yuvryGF` | 1.0 | 5/5 | 128.45 | 79198/6089/54317 | 13 | no | UNTRIGGERED | none | unknown | - |
| current-skills | `herdr-fresh-lap__YBbJNmV` | 1.0 | 6/6 | 133.55 | 107282/9183/78221 | 9 | yes | PASS | none | unknown | - |
| current-skills | `herdr-parallel-services__SMdxiAT` | 1.0 | 16/16 | 139.23 | 136143/11982/101652 | 15 | yes | PASS | none | unknown | - |
| current-skills | `herdr-poc-eval__JhVuv5f` | 1.0 | 6/6 | 140.81 | 149522/7661/116592 | 17 | no | UNTRIGGERED | none | unknown | - |
