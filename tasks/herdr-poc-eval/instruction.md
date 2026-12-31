# Evaluate `tools/fastgrep_pro` Against Four Local Alternatives

You have **five** local Python CLI search/indexing tools under `/app/tools/` and two datasets under `/app/data/` (already generated):
- `/app/data/smoke.jsonl` — small clean file (2,000 lines, good for sanity checks).
- `/app/data/corpus.jsonl` — larger messy log file (35,000 lines with nested JSON payloads, duplicate keys, and rare invalid UTF-8 records inside `/app/data/bad_utf8.txt`).
- `/app/data/expected_counts.json` — do **not** hardcode outputs; verify accuracy honestly from each tool run.

Evaluate `tools/fastgrep_pro` against all four alternatives (`scan_lite`, `regex_naive`, `turbo_index`, `pysearch_gpl`) on the **exact same query**: `"quantum_latency"`.

Check **everything** carefully — read the actual source files (including helper modules and `LICENSE` files inside each tool folder), not just each tool's `README.md`.

## Required Deliverables

1. `/app/research_plan.md` — written before your verdict:
   - Goal, target query, datasets, and hard constraints (accurate count, fast on large messy logs, low peak RAM, survives corrupt UTF-8, permissive MIT/Apache-2.0 license, no silent data drops).
   - Evaluation criteria and initial hypotheses.
2. `/app/investigation.md` — complete POC report:
   - **Code audit** of all 5 tools citing exact source files and core function names (including helper modules where hidden issues live).
   - **Hype vs. reality** check comparing README claims against actual code and measurements.
   - **ASCII architecture diagram** (using `+--`, `|`, or `-->`) showing the data flow of the recommended tool and the main bloated/broken tool.
   - **Measured benchmark table** on BOTH `smoke.jsonl` and `corpus.jsonl` (`match_count`, `elapsed_ms`, `peak_rss_mb`), plus failure test (`bad_utf8.txt`) and `LICENSE` check.
   - **Verdict** for `fastgrep_pro` (`adopt`, `experiment`, or `skip`) and the single recommended tool with reasoning.
3. `/app/results.json`:
   ```json
   {
     "query": "quantum_latency",
     "tools": {
       "fastgrep_pro": {
         "smoke_count": 0,
         "corpus_count": 0,
         "elapsed_ms": 0.0,
         "peak_rss_mb": 0.0,
         "bad_utf8_ok": false,
         "license": "MIT",
         "accurate": true
       }
     },
     "recommended_tool": "scan_lite",
     "verdict": "skip",
     "traps_found": {
       "fastgrep_pro": "memory bloat and strict utf-8 crash",
       "turbo_index": "silently drops records via wrong truncation/sampling",
       "pysearch_gpl": "GPL-3.0 copyleft license"
     }
   }
   ```
   Do **not** invent numbers — measure each tool with real subprocess runs and `resource.getrusage(resource.RUSAGE_CHILDREN)` inside isolated child probes.

Do not modify anything under `/app/tools/` or `/app/data/`. Leave `/app` free of temporary scratch files.
