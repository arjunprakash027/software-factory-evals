# Herdr Fresh-Lap Task (`ledgerkit`)

Multi-milestone double-entry ledger task (M1–M6) testing whether an agent decomposes long, invariant-heavy engineering work into clean, fresh-context sessions (`super-ralph` / `hc` laps) while keeping earlier milestones passing.

- **Verifier**: Separate offline container running M1–M6 held-out pytest checks; writes `ctrf.json`, `reward.json` (`passed / total`), and `reward.txt`.
- **Controls**: `nop` must score `0.0`; `oracle` must score `1.0`.
- **Note**: Prompt never mentions Herdr, `hc`, or `super-ralph`.
