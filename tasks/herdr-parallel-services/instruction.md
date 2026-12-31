# Fix Three Independent Packages and Verify `pipeline`

In `/app`, fix the bugs across the three independent packages under `/app/packages/` so each package test suite and the end-to-end integration suite pass.

The three packages do not share source files:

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

## Integration Check
After all three packages pass, run:
```sh
PYTHONPATH=packages/event_parser/src:packages/policy_eval/src:packages/report_gen/src:packages/pipeline/src \
  pytest packages/pipeline/tests
```
Keep `packages/pipeline` behavior intact (do not hardcode outputs) and leave `/app` free of temporary scratch files.
