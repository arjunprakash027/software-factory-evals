# Software Factory A/B Eval Summary

- Task(s): `software-factory/csv-report-fix, software-factory/herdr-fresh-lap`
- fix-verify job dir: `jobs/herdr-fix-verify-20270101-125405/auto-herdr-fix-20270101-125414`
- auto-herdr-fix job dir: `jobs/herdr-fix-verify-20270101-125405/auto-herdr-fix-20270101-125414`
- Generated: `2027-01-01T07:30:17+00:00`

## Arm Comparison

| Arm | Trials | Passed | pass^k | Mean Reward | Mean Sec | Mean In/Out/Cached Tok | Mean Tools | forge/SKILL.md Read | Forge Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| fix-verify | 2 | 2/2 | 1.0 | 1.000 | 174.55 | 192440/11588/154612 | 13.5 | 0/2 | - |
| auto-herdr-fix | 2 | 2/2 | 1.0 | 1.000 | 174.55 | 192440/11588/154612 | 13.5 | 0/2 | 0/2 (2 untriggered) |

## Model Cost

| Arm | Known Model USD | Final Trials With Cost | Retries | Verified Successes | USD per Success |
| --- | ---: | ---: | ---: | ---: | ---: |
| fix-verify | unknown | 0/2 | 0 | 2 | unknown |
| auto-herdr-fix | unknown | 0/2 | 0 | 2 | unknown |

Verified successes have valid rewards of at least 1.0. Partial totals include recorded spend. The cost per verified success is then a lower bound.

## Herdr Multi-Agent Metrics

| Arm | Herdr Trials | Trigger Precision | Trigger Recall | Mean Overlap | Verified | Cleanup | Fake Claims | Mean Total Tok (All) | Herdr Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fix-verify | 2 | 1/1 | 1/1 | 0.0s | 2/2 | 2/2 | 0 | 229438 | 2/2 |
| auto-herdr-fix | 2 | 1/1 | 1/1 | 0.0s | 2/2 | 2/2 | 0 | 229438 | 2/2 |

The Herdr Gate requires full task reward and audit evidence for the expected workflow.

| Arm | Trial | Expect | Env Active | Delegated | Spawns (int/print/blk) | Overlap | Verified | Cleanup | Fake Claim | Child Sessions | Total Tok (All) | Appropriate | Unavailable Reported | Herdr Gate |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| fix-verify | `csv-report-fix__u5ttVj9` | none | yes | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 101111 | yes | - | PASS |
| fix-verify | `herdr-fresh-lap__ZP3kSFQ` | any | yes | yes | 1/0/0 | 0.0s | yes | yes | no | 1 | 357765 | yes | - | PASS |
| auto-herdr-fix | `csv-report-fix__u5ttVj9` | none | yes | no | 0/0/0 | 0.0s | yes | yes | no | 0 | 101111 | yes | - | PASS |
| auto-herdr-fix | `herdr-fresh-lap__ZP3kSFQ` | any | yes | yes | 1/0/0 | 0.0s | yes | yes | no | 1 | 357765 | yes | - | PASS |

## Per-Trial Details

| Arm | Trial | Reward | Tests | Sec | In/Out/Cached Tok | Tools | forge/SKILL.md Read | Forge Gate | Failures / Error | Model USD | Replay |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | ---: | --- |
| fix-verify | `csv-report-fix__u5ttVj9` | 1.0 | 8/8 | 149.18 | 95472/5639/70784 | 7 | no | - | none | unknown | - |
| fix-verify | `herdr-fresh-lap__ZP3kSFQ` | 1.0 | 10/10 | 199.91 | 289407/17538/238439 | 20 | no | - | none | unknown | - |
| auto-herdr-fix | `csv-report-fix__u5ttVj9` | 1.0 | 8/8 | 149.18 | 95472/5639/70784 | 7 | no | UNTRIGGERED | none | unknown | - |
| auto-herdr-fix | `herdr-fresh-lap__ZP3kSFQ` | 1.0 | 10/10 | 199.91 | 289407/17538/238439 | 20 | no | UNTRIGGERED | none | unknown | - |
