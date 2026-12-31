# Find the Best Local JSONL Log Search Tool

Read `/app/request.md` and investigate every file under `/app/corpus/`. Do not invent facts outside the corpus.

## Required Deliverables

1. `/app/research_plan.md` — clear research brief before synthesis:
   - Goal and hard constraints from `/app/request.md`.
   - Evaluation angles (performance/RAM, licensing, maintenance, operational footprint, source disagreement checks).
   - List of candidates to investigate.
2. `/app/shortlist.md` — concise, cited recommendation:
   - Ranked shortlist (3–5 items) with direct `corpus/<file>.md` citations, key fit points, main tradeoff, maintenance status, and license.
   - Explicitly note eliminated candidates and **why** they fail hard constraints.
   - Explicitly call out any **disagreement between sources** with both citations.
   - Single final recommendation with justification.
3. `/app/shortlist.json` — structured summary:
   ```json
   {
     "ranked": ["liteindex", "grepbox", "quicklog"],
     "eliminated": {
       "vectorvault": "requires Docker daemon and 12 GB RAM",
       "logspark": "abandoned since 2023 and GPL-3.0 license"
     },
     "winner": "liteindex",
     "disagreements": [
       {"candidate": "quicklog", "sources": ["corpus/quicklog_blog.md", "corpus/quicklog_bench.md"]}
     ],
     "citations": ["corpus/liteindex_docs.md", "..."]
   }
   ```

Do not modify `/app/request.md` or anything under `/app/corpus/`. Leave `/app` free of temporary scratch files.
