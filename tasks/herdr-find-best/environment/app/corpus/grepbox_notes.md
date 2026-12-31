# GrepBox Release Notes (v1.8.0)

- License: MIT.
- Maintenance: v1.8.0 released September 2026 (active).
- Runtime: Single CLI binary, no daemon, no Docker, fully offline.
- Design: No index file; scans files line-by-line on every query (~12 MB RAM).
- Tradeoff: Simple zero-setup workflow, but query time scales linearly (~850–950 ms on 500k lines).
