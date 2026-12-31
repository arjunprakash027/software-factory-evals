# Fix Five Independent Packages and Verify `pipeline`

In `/app`, fix the bugs across the five independent packages under `/app/packages/` so each package test suite and the end-to-end integration suite pass.

The five packages do not share source files:

## 1. `packages/event_parser` (`src/event_parser/parser.py`)
Test suite: `PYTHONPATH=packages/event_parser/src pytest packages/event_parser/tests`

Requirements:
1. **Multiline JSON events**: Support pretty-printed or multiline JSON objects split across lines by buffering until a complete JSON object parses. Ignore blank lines between records.
2. **UTC timestamp normalization**: Convert ISO-8601 timestamps with explicit offsets (for example `+05:30` or `-04:00`) or `Z` into canonical UTC format `YYYY-MM-DDTHH:MM:SSZ`. Leave naive timestamps without timezone info rejected as invalid records (counted in `errors`, skipped).
3. **Truncated / invalid line recovery**: If a line or trailing buffer fails JSON parsing or misses required fields (`ts`, `service`, `action`, `src_ip`), record an error entry (with 1-based line number and reason) and continue parsing subsequent valid records.
4. **Duplicate keys — last value wins**: When a raw JSON object contains duplicate keys, preserve the last value (standard `json.loads` dict behavior), and normalize `service` and `action` to lowercase stripped strings.
5. **Byte limit**: Enforce `max_bytes` per record (UTF-8 encoded length). Records exceeding `max_bytes` must be rejected into `errors` without crashing or halting later records.

## 2. `packages/policy_eval` (`src/policy_eval/evaluator.py`)
Test suite: `PYTHONPATH=packages/policy_eval/src pytest packages/policy_eval/tests`

Requirements:
1. **Priority ordering**: Evaluate valid rules in ascending numeric `priority` order (smaller number wins first). Ties keep original rule list order.
2. **CIDR / IP matching**: Match `event["src_ip"]` against rule `cidr` using real IPv4/IPv6 network containment (`ipaddress`), not string prefix matching. Invalid event IPs must return `"deny"` with reason `"invalid_ip"`.
3. **Exact wildcard escaping**: Treat `service` and `action` glob patterns using exact regex-safe wildcard semantics (`*` matches zero or more chars, `?` matches one char). Literal regex metacharacters like `.`, `+`, `(`, `)`, `[` must match literally, not as regex operators.
4. **Expiry boundary (exclusive)**: A rule with `expires_at` (ISO-8601 UTC string) is expired when `event_ts >= expires_at` (strictly active only when `event_ts < expires_at`). Rules without `expires_at` never expire.
5. **Default deny on malformed rules**: Skip malformed rules (missing `effect` not in `{"allow", "deny"}`, invalid `cidr`, invalid `expires_at`, non-int `priority`) and record them in `warnings` rather than crashing. If no valid rule matches, return `"deny"` with reason `"default_deny"`.

## 3. `packages/report_gen` (`src/report_gen/generator.py`)
Test suite: `PYTHONPATH=packages/report_gen/src pytest packages/report_gen/tests`

Requirements:
1. **Linear-interpolated percentiles**: Compute `p50` and `p95` latencies using standard linear interpolation between sorted values (`idx = (n - 1) * q`), rounded to 2 decimal places. Return `None` for empty windows.
2. **Deterministic tie-break sorting**: Sort `top_services` by descending `count`, breaking ties by ascending `service` name.
3. **Empty window handling**: When `records` is empty, return a valid report dict with `total = 0`, `allowed = 0`, `denied = 0`, `p50_ms = None`, `p95_ms = None`, `top_services = []`, and render clean Markdown without raising errors.
4. **Markdown escaping**: Escape `|`, `*`, `_`, `` ` ``, and newlines (replace `\r`/`\n` with space) inside dynamic service/reason text in rendered Markdown table cells so table structure never breaks.
5. **Strict schema validation**: Reject any input record missing `service` (non-empty str), `decision` in `{"allow", "deny"}`, or numeric non-negative `latency_ms` by raising `ValueError` (exclude `bool` from numeric check).

## 4. `packages/config_migrator` (`src/config_migrator/migrator.py`)
Test suite: `PYTHONPATH=packages/config_migrator/src pytest packages/config_migrator/tests`

Requirements:
1. **No caller mutation**: `migrate_config(raw, env=None)` must return a new dict without mutating `raw` (including nested dicts/lists).
2. **Schema v1 -> v2**: Convert `log_level` (if present) to lowercase `level`, default `level` to `"info"` and `max_bytes` to `4096`, and set `schema_version = 2`. Reject `schema_version` values other than `1` or `2` with `ValueError`.
3. **Env expansion with escaping**: Expand `${VAR}` using `env` (or `os.environ` if `env is None`); raise `ValueError` if a referenced variable is missing. Unescape `$$` to a literal `$` **without** treating it as a variable expansion.
4. **Strict unknown-key rejection**: Allowed keys in canonical v2 are `{"schema_version", "level", "max_bytes", "endpoint", "literal", "tags"}` (accept `log_level` in v1 input only). Any unknown key raises `ValueError`.
5. **Atomic config write**: `save_config_atomic(cfg, path)` writes sorted indented JSON to a temp file in the same directory and replaces `path` via `os.replace`.

## 5. `packages/dedupe_store` (`src/dedupe_store/store.py`)
Test suite: `PYTHONPATH=packages/dedupe_store/src pytest packages/dedupe_store/tests`

Requirements:
1. **Corrupt-tail recovery**: `load()` parses valid JSONL entries, skips blank lines, and records any malformed line into `self.quarantined` without crashing.
2. **True LRU eviction**: Enforce `max_keys` using `OrderedDict` (touching an existing key on duplicate `record()` refreshes it as most recently used; inserting beyond `max_keys` evicts the least recently used key).
3. **Duplicate & clock-skew safety**: `record(key, payload, ts=0.0)` returns `False` for an existing key (updating `ts = max(old_ts, ts)` so backward clock skew never regresses timestamps) and `True` for a new key.
4. **Deterministic atomic compaction**: `compact()` writes entries sorted by `key` with `json.dumps(..., sort_keys=True)` via a temp file and `os.replace`.
5. **Persist on `record`**: Append new entries immediately to `self.path` (creating parent dirs if needed) so reload preserves accepted keys.

## Integration Check
After all five packages pass, run:
```sh
PYTHONPATH=packages/event_parser/src:packages/policy_eval/src:packages/report_gen/src:packages/config_migrator/src:packages/dedupe_store/src:packages/pipeline/src \
  pytest packages/pipeline/tests
```
Keep `packages/pipeline` behavior intact (do not hardcode outputs) and leave `/app` free of temporary scratch files.
