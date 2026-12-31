# LiteIndex Official Documentation & Changelog

- License: Apache-2.0.
- Maintenance: v2.4.1 released October 2026 (weekly commits, active maintainers).
- Runtime: Single static CLI binary (~8 MB), zero daemon, zero Docker, offline-first.
- Memory footprint: ~32 MB peak RAM indexing 500k JSONL lines; ~14 MB during queries.
- Query latency: 120 ms median on 500k lines (cold index open + query).
- Main tradeoff: Index build takes ~3.5 s once per log file rotation; BM25/exact search only (no semantic embeddings).
