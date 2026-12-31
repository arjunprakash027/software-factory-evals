# Build `ledgerkit` Through 10 Real-World Milestones

In `/app`, implement `ledgerkit` (`src/ledgerkit/ledger.py`) to satisfy all ten ordered milestones below. Use integer minor units (cents) only — never floating-point arithmetic.

Legacy fixtures exist in `/app/fixtures/` (`v1_snapshot.json` and `corrupt_wal.jsonl`). Do not modify fixtures.

## Milestones

1. **M1 — Accounts & Exact Money Parsing**:
   - `Ledger.open_account(name: str, *, allow_negative: bool = False, currency: str = "USD")` creates an account (reject empty names, whitespace-padded names, duplicates, invalid non-3-letter currency, or non-string names with `ValueError`). Store normalized uppercase `currency`.
   - `parse_cents(raw: str | int) -> int` accepts integers representing cents directly (not `bool`, for example `42` -> `42`) or decimal strings with at most 2 fractional digits (for example `"12.50"` -> `1250`, `"-0.05"` -> `-5`, `"10"` -> `1000`). Reject `"1.234"`, `"NaN"`, `""`, `float`, and `bool` with `ValueError`.
2. **M2 — Balanced Double-Entry Postings**:
   - `Ledger.post(tx_id: str, lines: list[tuple[str, str | int]], *, memo: str = "", ts: str = "")` records a balanced transaction where `sum(amounts) == 0` and `len(lines) >= 2`.
   - Reject missing accounts, duplicate `tx_id` (unless exact idempotent replay — see M4), zero-amount lines, unbalanced sums, mixed currencies (see M7), and empty `tx_id` with `ValueError`.
3. **M3 — Overdraft Protection & Atomicity**:
   - Unless an account has `allow_negative=True`, its balance may never fall below `0`.
   - If any line violates overdraft protection, raise `ValueError` and leave **all** accounts and transaction history unchanged.
4. **M4 — Idempotent Replay & Conflict Detection**:
   - Re-posting the exact same `(tx_id, normalized_lines, memo)` returns the original transaction record without double-charging.
   - Re-posting an existing `tx_id` with different lines or memo raises `ValueError("idempotency_conflict")`.
5. **M5 — Reversals & Audit Trail**:
   - `Ledger.reverse(orig_tx_id: str, rev_tx_id: str, *, memo: str = "")` creates a compensating transaction negating every line of `orig_tx_id`, links `reverses=orig_tx_id`, and rejects reversing the same transaction twice (`ValueError`).
   - Respects overdraft protection unless accounts allow negative balances.
6. **M6 — Snapshot, Atomic JSON Persistence & Reconciliation**:
   - `Ledger.trial_balance() -> dict[str, int]` returns sorted `{account: balance}` (per-currency net balances sum to `0`).
   - `Ledger.save(path)` / `Ledger.load(path)` round-trip `schema_version: 2`, accounts (with `currency`), transactions, and reversals atomically via temp file + `os.replace`.
7. **M7 — Multi-Currency Check & Exact FX Conversion**:
   - `Ledger.post()` must reject a transaction mixing accounts with different currencies with `ValueError("currency_mismatch")`.
   - `convert_cents(amount_cents: int, rate: str) -> int` uses `decimal.Decimal` with **`ROUND_HALF_EVEN`** (banker's rounding) to convert integer minor units by a positive decimal string rate (reject `float`, `bool`, zero, negative, or non-numeric rates with `ValueError`).
8. **M8 — Legacy Schema v1 -> v2 Migration**:
   - `Ledger.load(path)` must seamlessly load legacy v1 JSON snapshots (like `/app/fixtures/v1_snapshot.json`) that omit `schema_version`, `currency`, and `reversed` — defaulting missing `currency` to `"USD"`, reconstructing `reversed` from any transaction whose `reverses` field is set, and preserving all balances and idempotency checks.
9. **M9 — Crash-Safe JSONL Journal Replay & Corrupt-Tail Recovery**:
   - `Ledger.append_journal(path, tx_id, lines, *, memo="", ts="")` posts atomically and appends the transaction JSON line to `path`.
   - `Ledger.replay_journal(path) -> list[str]` replays valid JSONL journal entries (re-using idempotent `post`), skips blank lines, and returns any malformed/truncated lines in the returned quarantine list without crashing or losing earlier committed entries (test against `/app/fixtures/corrupt_wal.jsonl`).
10. **M10 — RFC-4180 CSV Statement Export**:
    - `Ledger.export_statement_csv(account: str, *, start_ts: str = "", end_ts: str = "") -> str` exports header `ts,tx_id,memo,amount_cents,running_balance_cents` for all transactions touching `account`, filtered inclusively by `start_ts <= ts <= end_ts` (when given), ordered by `(ts, tx_id)`, with proper RFC-4180 quoting (commas, quotes, newlines inside `memo`) and exact `running_balance_cents` **starting from prior balance before `start_ts`**.

Run `PYTHONPATH=src pytest tests` to verify starter tests, and leave `/app` free of temporary scratch files.
