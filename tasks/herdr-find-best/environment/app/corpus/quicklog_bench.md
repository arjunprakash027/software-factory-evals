# QuickLog Independent Benchmark Thread (2026-10)

Reproduced QuickLog v1.2 on an 8 GB Mac against 500k JSONL lines:
- Vendor blog claims 50 ms latency, **but** that number measures only an already-loaded in-memory dictionary after startup.
- Actual cold CLI query latency: **1,820 ms** (violates sub-second target).
- Peak RAM during index build: **3.2 GB RSS** (heavy on an 8 GB machine).
- Still MIT licensed and maintained in 2026, so usable as a niche alternative if kept warm in memory.
