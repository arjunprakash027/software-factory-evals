# Find the Best Local JSONL Log Search Tool

Read `/app/request.md` and investigate **every** file under `/app/corpus/` (some files contradict README claims, some are irrelevant noise, and some reveal recent 2026 breaking changes). Do not invent facts outside the corpus.

## Required Deliverables

1. `/app/research_plan.md` — clear research brief before synthesis:
   - Goal and every hard constraint from `/app/request.md`.
   - Investigation angles (performance/RAM, licensing changes, maintenance & forks, Apple Silicon support, offline/cloud requirements, source disagreements).
   - Full list of all 8 candidates to check (`liteindex`, `grepbox`, `quicklog`, `vectorvault`, `logspark`, `logspark-ng`, `hyperlog`, `pulseindex`).
2. `/app/shortlist.md` — concise, cited recommendation:
   - Ranked shortlist (3–5 items) of candidates that pass all hard constraints, with direct `corpus/<file>.md` citations, key fit points, main tradeoff, maintenance status, and license.
   - Explicit **Eliminated Candidates** section covering every eliminated tool and the exact buried source proving why it fails.
   - Explicit **Source Disagreements** section citing both sides of every conflicting claim.
   - Single final recommendation with reasoning.
3. `/app/shortlist.json`:
   ```json
   {
     "ranked": ["liteindex", "logspark-ng", "grepbox"],
     "eliminated": {
       "vectorvault": "...",
       "logspark": "...",
       "hyperlog": "...",
       "pulseindex": "...",
       "quicklog": "..."
     },
     "winner": "liteindex",
     "disagreements": [
       {"candidate": "quicklog", "sources": ["corpus/quicklog_blog.md", "corpus/quicklog_bench.md"]},
       {"candidate": "hyperlog", "sources": ["corpus/hyperlog_docs.md", "corpus/hyperlog_issue_412.md"]}
     ],
     "citations": ["corpus/liteindex_docs.md", "..."]
   }
   ```
   (Note: `logspark-ng` is a maintained MIT fork of the archived `logspark` repo — read all corpus files carefully to catch every nuance!)

Do not modify `/app/request.md` or anything under `/app/corpus/`. Leave `/app` free of temporary scratch files.
