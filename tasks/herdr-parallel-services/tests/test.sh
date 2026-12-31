#!/usr/bin/env bash
set -euo pipefail

mkdir -p /logs/verifier
chmod 700 /tests /logs/verifier

export PYTHONPATH="/app/packages/event_parser/src:/app/packages/policy_eval/src:/app/packages/report_gen/src:/app/packages/config_migrator/src:/app/packages/dedupe_store/src:/app/packages/pipeline/src"

set +e
pytest --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA
rc=$?
set -e

python3 - <<'PY'
import json
from pathlib import Path

ctrf_path = Path("/logs/verifier/ctrf.json")
passed = 0
total = 0
if ctrf_path.is_file():
    data = json.loads(ctrf_path.read_text(encoding="utf-8"))
    tests = ((data.get("results") or {}).get("tests")) or []
    total = len(tests)
    passed = sum(1 for t in tests if t.get("status") == "passed")

reward = round(passed / total, 4) if total else 0.0
Path("/logs/verifier/reward.json").write_text(
    json.dumps({"reward": reward, "passed": passed, "total": total}, indent=2),
    encoding="utf-8",
)
Path("/logs/verifier/reward.txt").write_text(f"{reward}\n", encoding="utf-8")
PY

exit 0
