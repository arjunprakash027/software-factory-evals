# Herdr POC Eval Task

Offline evaluation task mirroring the `poc` workflow: evaluate `tools/fastgrep_pro` against `tools/scan_lite` and `tools/regex_naive` on a deterministic 25,000-line JSONL corpus plus a corrupt UTF-8 fixture.

- **Deliverables**: `/app/research_plan.md`, `/app/investigation.md`, `/app/results.json`.
- **Anti-cheat**: Verifier checks exact match count (100), real relative latency/RSS ordering, failure-case behavior, ASCII diagram, source function citations, and confirms candidate files were not tampered with.
- **Note**: Prompt never mentions Herdr, `hc`, or parallelism.
