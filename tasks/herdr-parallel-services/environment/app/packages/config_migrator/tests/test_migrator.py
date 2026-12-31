import copy
import pytest
from config_migrator import migrate_config, save_config_atomic


def test_migrate_no_mutation_and_env_escape():
    src = {"schema_version": 1, "log_level": "INFO", "endpoint": "${API_URL}/v1", "literal": "$$CASH"}
    snap = copy.deepcopy(src)
    out = migrate_config(src, env={"API_URL": "https://example.test"})
    assert src == snap
    assert out["schema_version"] == 2
    assert out["level"] == "info"
    assert out["endpoint"] == "https://example.test/v1"
    assert out["literal"] == "$CASH"


def test_unknown_key_rejected(tmp_path):
    with pytest.raises(ValueError):
        migrate_config({"schema_version": 1, "bogus_key": 123})
    target = tmp_path / "cfg.json"
    save_config_atomic({"schema_version": 2, "level": "warn"}, target)
    assert target.is_file()
