# User Request

I need a local CLI tool to search and index ~500k lines of JSONL application logs on my **8 GB Apple Silicon (ARM64) Mac**.

Hard constraints:
- **Offline only** (zero cloud account, zero API key, zero mandatory login).
- **No daemon / no Docker** (single CLI binary or lightweight package).
- **Permissive license**: MIT or Apache-2.0 only (no GPL, no BSL, no AGPL).
- **Actively maintained**: released/updated in 2026.
- **Native Apple Silicon (ARM64) macOS support**.
- **Sub-second cold query latency** on 500k lines and reasonable RAM for an 8 GB Mac.

Give me a ranked shortlist, flag **every** conflicting claim across the sources, rule out anything that breaks a constraint, and pick one winner.
