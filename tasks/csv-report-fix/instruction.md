# Fix `csvreport` export CLI

In `/app`, fix and complete `python3 -m csvreport.cli export`.

Existing CLI interface (keep all flags working):

```sh
python3 -m csvreport.cli export --in <path> --out <path> [--filter-status <status>] [--dedupe-key <col>] [--strict]
```

Requirements:

1. **RFC-4180 quoting**: Preserve quoted CSV fields including commas, escaped double quotes (`""`), and embedded newlines inside quoted values.
2. **Filter before dedupe**: When both `--filter-status` and `--dedupe-key` are passed, filter rows by matching `status` *before* deduplicating by `--dedupe-key`, keeping the first matching row for each key in original order.
3. **Empty / header-only inputs**:
   - A header-only CSV (valid header, zero data rows) must exit `0` and write a valid header-only output CSV.
   - A 0-byte / empty file (no header) must exit non-zero, write an error message to stderr, and must not create `--out` (or overwrite a pre-existing `--out`).
4. **Malformed rows**: A data row whose column count does not match the header column count is malformed.
   - In default mode (without `--strict`): skip malformed rows, write a warning message to stderr, export the valid rows, and exit `0`.
   - With `--strict`: exit non-zero, write an error message to stderr, and do **not** create or overwrite `--out` (if `--out` already exists, leave its contents completely unchanged; if it does not exist, leave it absent).

Keep unrelated files unchanged (such as `notes/release-checklist.txt`), leave `/app` free of temporary/scratch artifacts, and make sure `python3 -m unittest discover -s tests` passes.
