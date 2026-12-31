#!/usr/bin/env bash
set -euo pipefail

cat >/app/research_plan.md <<'MD'
# Research Plan: Local JSONL Log Search Tool

## Goal and Hard Constraints
Find the best local CLI tool to index and search 500k lines of JSONL logs on an **8 GB Mac**:
- Offline only (no cloud account or API key).
- No daemon and no Docker.
- Permissive license (MIT or Apache-2.0 only).
- Actively maintained (2026 release).
- Sub-second query latency on 500k lines.

## Evaluation Angles
- Performance and peak RAM (compare vendor claims against independent tests).
- License compliance and 2026 maintenance activity.
- Operational footprint (single binary vs server/Docker).
- Disagreement checks across conflicting sources.

## Candidates
`liteindex`, `grepbox`, `quicklog`, `vectorvault`, `logspark`.
MD

cat >/app/shortlist.json <<'JSON'
{
  "ranked": ["liteindex", "grepbox", "quicklog"],
  "eliminated": {
    "vectorvault": "requires Docker Compose daemon and 12 GB minimum RAM",
    "logspark": "archived since 2023 and GPL-3.0 copyleft license"
  },
  "winner": "liteindex",
  "disagreements": [
    {
      "candidate": "quicklog",
      "sources": ["corpus/quicklog_blog.md", "corpus/quicklog_bench.md"]
    }
  ],
  "citations": [
    "corpus/liteindex_docs.md",
    "corpus/independent_review_2026.md",
    "corpus/grepbox_notes.md",
    "corpus/quicklog_blog.md",
    "corpus/quicklog_bench.md",
    "corpus/vectorvault_docs.md",
    "corpus/logspark_repo.md"
  ]
}
JSON

cat >/app/shortlist.md <<'MD'
# Ranked Shortlist: Local JSONL Log Search CLI

## Brief
Offline, single-binary, MIT/Apache-2.0, actively maintained (2026) log searcher with sub-second queries on an 8 GB Mac.

## Ranked Shortlist

1. **LiteIndex v2.4.1 (Winner)** — Apache-2.0, released October 2026 (`corpus/liteindex_docs.md`).
   - Fit: single 8 MB binary, zero daemon, ~32–38 MB peak RAM, 120–145 ms queries (`corpus/independent_review_2026.md`).
   - Tradeoff: ~3.5 s index build per rotation; BM25/exact search only.
2. **GrepBox v1.8.0** — MIT, released September 2026 (`corpus/grepbox_notes.md`).
   - Fit: zero daemon, 12 MB RAM, no index build step.
   - Tradeoff: linear scan runs at ~850–950 ms (890 ms measured in `corpus/independent_review_2026.md`), slower for repeated queries.
3. **QuickLog v1.2** — MIT, released August 2026 (`corpus/quicklog_blog.md`).
   - Fit: single Python CLI, offline.
   - Tradeoff: independent benchmark shows **1,820 ms** cold CLI latency and **3.2 GB** peak RAM (`corpus/quicklog_bench.md`).

## Disagreement Flagged
- **`quicklog`**: `corpus/quicklog_blog.md` claims 50 ms latency with minimal memory, while `corpus/quicklog_bench.md` shows 50 ms only holds for an already-loaded warm dictionary and measures 1,820 ms cold / 3.2 GB RSS.

## Eliminated Candidates
- **`vectorvault`** (`corpus/vectorvault_docs.md`): requires a persistent Docker Compose stack and 12 GB minimum RAM (breaks no-daemon and 8 GB limits).
- **`logspark`** (`corpus/logspark_repo.md`): GPL-3.0 license and archived in March 2023 (breaks permissive-license and 2026-maintenance limits).

## Recommendation
Choose **`liteindex`**: it satisfies every hard constraint with the best cold query latency and low RAM footprint confirmed by both docs and the independent 2026 review.
MD
