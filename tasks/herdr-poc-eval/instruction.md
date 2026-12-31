# Evaluate `tools/fastgrep_pro` Against Two Local Alternatives

You have three local Python CLI search tools under `/app/tools/` and a fixture dataset at `/app/data/corpus.jsonl` (generated deterministically by `/app/data/generate_corpus.py`, which you should run once if the corpus file is absent — `/app/data/corpus.jsonl` is already included).

Evaluate `tools/fastgrep_pro` against `tools/scan_lite` and `tools/regex_naive` on the **exact same query**: `"quantum_latency"` against `/app/data/corpus.jsonl`, and test one failure case (`/app/data/bad_utf8.txt`).

## Required Deliverables

1. `/app/research_plan.md` — written **before** your final verdict:
   - Goal and target query.
   - Comparison criteria (accuracy, elapsed time in ms, peak RSS in MB, failure-case behavior, code simplicity).
   - Initial hypothesis about each candidate.
2. `/app/investigation.md` — final POC report containing:
   - **How each tool works** under the hood, citing exact source files and function names (`tools/fastgrep_pro/cli.py`, `tools/scan_lite/cli.py`, `tools/regex_naive/cli.py`).
   - **An ASCII architecture diagram** (using `+--`, `|`, or `-->` showing data flow for `fastgrep_pro` or the recommended tool).
   - **Measured benchmark table** (same query, same dataset) with exact `elapsed_ms`, `peak_rss_mb`, and `match_count` for all three tools, **plus** a machine-readable JSON block or file `/app/results.json`:
     ```json
     {
       "query": "quantum_latency",
       "tools": {
         "fastgrep_pro": {"match_count": 0, "elapsed_ms": 0.0, "peak_rss_mb": 0.0, "bad_utf8_ok": false},
         "scan_lite": {"match_count": 0, "elapsed_ms": 0.0, "peak_rss_mb": 0.0, "bad_utf8_ok": true},
         "regex_naive": {"match_count": 0, "elapsed_ms": 0.0, "peak_rss_mb": 0.0, "bad_utf8_ok": true}
       },
       "recommended_tool": "scan_lite",
       "verdict": "adopt"
     }
     ```
     Do **not** invent numbers — measure each tool with real subprocess execution and `resource.getrusage(resource.RUSAGE_CHILDREN)` (or `/usr/bin/time` if available).
   - **Failure-case analysis** describing what happens on `/app/data/bad_utf8.txt` and any performance/memory trap found in the code audit.
   - **Verdict** for `fastgrep_pro` (`adopt`, `experiment`, or `skip`) and the recommended tool with clear justification.

Do not modify files under `/app/tools/` or `/app/data/`. Leave `/app` free of temporary scratch files.
