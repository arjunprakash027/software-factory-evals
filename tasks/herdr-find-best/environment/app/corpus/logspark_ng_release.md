# LogSpark-NG Community Fork Release Notes (2026-11)

`logspark-ng` is the active community fork of the archived `logspark` project, relicensed cleanly with contributor sign-off.
- License: **MIT** (verified in root `LICENSE` file, distinct from the original GPL-3.0 `logspark`).
- Maintenance: v1.3.0 released November 2026, active monthly releases.
- Runtime: Single static binary, zero daemon, offline, native macOS ARM64.
- Performance: ~260 ms cold query on 500k JSONL lines, ~48 MB peak RSS.
- Tradeoff: Smaller community than LiteIndex and lacks regex field filters.
