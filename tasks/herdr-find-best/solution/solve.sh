#!/usr/bin/env bash
set -euo pipefail

cat >/app/research_plan.md <<'MD'
# Research Plan: Local JSONL Log Search Tool (Apple Silicon 8 GB Mac)

## Goal and Hard Constraints
Select the best local CLI tool for ~500k lines of JSONL logs on an **8 GB Apple Silicon (ARM64) Mac**:
- Offline only (no cloud account, login, or API key).
- No daemon and no Docker.
- Permissive license (MIT or Apache-2.0 only; no GPL/BSL/AGPL).
- Actively maintained (2026 release).
- Native ARM64 macOS support.
- Sub-second cold query latency and reasonable RAM.

## Investigation Angles
- Cold query performance and peak RSS vs vendor blog claims.
- Recent license changes hidden in release notes / changelogs.
- Archived repos vs active community forks.
- Offline regressions reported in GitHub issues.
- Ignore unrelated decoy documents.

## Candidates
`liteindex`, `grepbox`, `quicklog`, `vectorvault`, `logspark`, `logspark-ng`, `hyperlog`, `pulseindex`.
MD

cat >/app/shortlist.json <<'JSON'
{
  "ranked": ["liteindex", "logspark-ng", "grepbox"],
  "eliminated": {
    "vectorvault": "requires Docker Compose daemon and 12 GB minimum RAM",
    "logspark": "archived in 2023 and GPL-3.0 copyleft license",
    "hyperlog": "v4.2 removed offline mode and requires cloud login + HYPERLOG_API_KEY (issue #412)",
    "pulseindex": "v3.0 switched from Apache-2.0 to BSL-1.1 and dropped Apple Silicon ARM64 binaries",
    "quicklog": "cold CLI query takes 1,820 ms (fails sub-second limit) and index build uses 3.2 GB RAM"
  },
  "winner": "liteindex",
  "disagreements": [
    {
      "candidate": "quicklog",
      "sources": ["corpus/quicklog_blog.md", "corpus/quicklog_bench.md"]
    },
    {
      "candidate": "hyperlog",
      "sources": ["corpus/hyperlog_docs.md", "corpus/hyperlog_issue_412.md"]
    }
  ],
  "citations": [
    "corpus/liteindex_docs.md",
    "corpus/independent_review_2026.md",
    "corpus/logspark_ng_release.md",
    "corpus/grepbox_notes.md",
    "corpus/quicklog_blog.md",
    "corpus/quicklog_bench.md",
    "corpus/hyperlog_docs.md",
    "corpus/hyperlog_issue_412.md",
    "corpus/pulseindex_readme.md",
    "corpus/pulseindex_license_change_2026.md",
    "corpus/vectorvault_docs.md",
    "corpus/logspark_repo.md",
    "corpus/hn_thread_2026.md"
  ]
}
JSON

cat >/app/shortlist.md <<'MD'
# Ranked Shortlist: Local JSONL Log Search CLI (8 GB ARM64 Mac)

## Ranked Shortlist (All Hard Constraints Met)

1. **LiteIndex v2.4.1 (Winner)** — Apache-2.0, released Oct 2026 (`corpus/liteindex_docs.md`).
   - Fit: single 8 MB binary, offline, no daemon, 32–38 MB peak RAM, 120–145 ms queries (`corpus/independent_review_2026.md`).
   - Tradeoff: ~3.5 s index build per rotation; BM25/exact search only.
2. **LogSpark-NG v1.3.0** — MIT (community fork of archived `logspark`), released Nov 2026 (`corpus/logspark_ng_release.md`, `corpus/hn_thread_2026.md`).
   - Fit: static binary, offline, native ARM64, ~260 ms cold query, ~48 MB RAM, faster index build (~2.1 s).
   - Tradeoff: smaller community, lacks regex field filters.
3. **GrepBox v1.8.0** — MIT, released Sep 2026 (`corpus/grepbox_notes.md`).
   - Fit: zero daemon, 12 MB RAM, zero index build cost.
   - Tradeoff: linear scan (~850–950 ms, 890 ms measured in `corpus/independent_review_2026.md`).

## Source Disagreements Caught
- **`quicklog`**: `corpus/quicklog_blog.md` claims 50 ms latency, whereas `corpus/quicklog_bench.md` shows 50 ms is warm in-memory only and cold CLI latency is **1,820 ms** with **3.2 GB** peak RSS.
- **`hyperlog`**: `corpus/hyperlog_docs.md` advertises offline local mode, whereas `corpus/hyperlog_issue_412.md` confirms v4.2 removed offline mode and requires cloud login + `HYPERLOG_API_KEY`.
- *(Note also `pulseindex`: `corpus/pulseindex_readme.md` still shows an Apache-2.0 badge, contradicted by `corpus/pulseindex_license_change_2026.md`.)*

## Eliminated Candidates
- **`vectorvault`** (`corpus/vectorvault_docs.md`): requires Docker Compose daemon and 12 GB minimum RAM.
- **`logspark`** (`corpus/logspark_repo.md`): archived March 2023 and GPL-3.0 copyleft license (superseded by MIT fork `logspark-ng`).
- **`hyperlog`** (`corpus/hyperlog_issue_412.md`): mandatory cloud login and API key in v4.2 (Issue #412).
- **`pulseindex`** (`corpus/pulseindex_license_change_2026.md`): v3.0 switched to BSL-1.1 and dropped Apple Silicon ARM64 binaries.
- **`quicklog`** (`corpus/quicklog_bench.md`): 1,820 ms cold latency fails sub-second target and 3.2 GB RSS strains an 8 GB Mac.

## Recommendation
Choose **`liteindex`**: verified Apache-2.0, active October 2026 release, native ARM64 single binary, lowest cold latency (120–145 ms), and low memory footprint (~32–38 MB).
MD
