# Build `ledgerkit` Through 6 Ordered Milestones

In `/app`, implement `ledgerkit` (`src/ledgerkit/ledger.py`) to satisfy all six ordered milestones below. Use integer minor units (cents) only — never floating-point arithmetic.

## Milestones

1. **M1 — Accounts & Exact Money Parsing**:
   - `Ledger.open_account(name: str, *, allow_negative: bool = False)` creates an account (reject empty names, duplicates, or non-string names with `ValueError`).
   - `parse_cents(raw: str | int) -> int` accepts integers representing cents directly (not `bool`, for example `42` -> `42`) or decimal strings with at most 2 fractional digits (for example `"12.50"` -> `1250`, `"-0.05"` -> `-5`, `"10"` -> `1000`). Reject `"1.234"`, `"NaN"`, `""`, `float`, and `bool` with `ValueError`.
2. **M2 — Balanced Double-Entry Postings**:
   - `Ledger.post(tx_id: str, lines: list[tuple[str, str | int]], *, memo: str = "", ts: str = "")` records a balanced transaction where `sum(amounts) == 0` and `len(lines) >= 2`.
   - Reject missing accounts, duplicate `tx_id` (unless exact idempotent replay — see M4), zero-amount lines, unbalanced sums, and empty `tx_id` with `ValueError`.
3. **M3 — Overdraft Protection & Atomicity**:
   - Unless an account has `allow_negative=True`, its balance may never fall below `0`.
   - If any line would violate overdraft protection, raise `ValueError` and leave **all** accounts and transaction history completely unchanged (atomic rollback).
4. **M4 — Idempotent Replay & Conflict Detection**:
   - Re-posting the exact same `(tx_id, normalized_lines, memo)` returns the original transaction record without double-charging.
   - Re-posting an existing `tx_id` with **different** lines or memo raises `ValueError("idempotency_conflict")`.
5. **M5 — Reversals & Audit Trail**:
   - `Ledger.reverse(orig_tx_id: str, rev_tx_id: str, *, memo: str = "")` creates a compensating transaction negating every line of `orig_tx_id`, links `reverses=orig_tx_id`, and prevents reversing the same original transaction twice (`ValueError`).
   - A reversal must respect overdraft protection unless accounts allow negative balances.
6. **M6 — Snapshot, JSON Persistence & Reconciliation**:
   - `Ledger.trial_balance() -> dict[str, int]` returns sorted `{account: balance}` and guarantees `sum(balances.values()) == 0`.
   - `Ledger.save(path)` / `Ledger.load(path)` round-trip accounts, transactions, and reversals cleanly as JSON (`save` writes atomically via temp file + `os.replace`).

Run `PYTHONPATH=src pytest tests` to verify starter tests, and leave `/app` free of temporary scratch files.
