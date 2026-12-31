# Independent Review: LiteIndex vs GrepBox (2026-12)

Tested on an 8 GB Apple Silicon Mac with 500,000 JSONL log lines:
- **LiteIndex v2.4.1**: 145 ms query latency, 38 MB peak RSS, zero background processes. Confirmed Apache-2.0 in `LICENSE`.
- **GrepBox v1.8.0**: 890 ms query latency (linear streaming scan, no persistent index), 12 MB peak RSS, MIT license, released September 2026. Zero index build cost, which helps for one-off files, but repeated queries run much slower than LiteIndex.
