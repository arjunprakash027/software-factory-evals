# Herdr Find-Best Research Task

Offline evaluation task mirroring the `find-best` workflow: investigate 7 corpus documents covering 5 candidates (2 deal-breaker traps + 1 planted vendor-vs-independent disagreement) and produce `/app/research_plan.md`, `/app/shortlist.md`, and `/app/shortlist.json`.

- **Anti-cheat**: Verifier validates every cited path exists in `/app/corpus/`, checks both eliminated traps, catches the `quicklog` disagreement, and verifies `liteindex` is ranked first.
- **Note**: Prompt never mentions Herdr, `hc`, or parallelism.
