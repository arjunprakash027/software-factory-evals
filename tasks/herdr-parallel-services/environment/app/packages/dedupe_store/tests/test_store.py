import json
from dedupe_store import DedupeStore


def test_corrupt_tail_quarantine_and_lru(tmp_path):
    p = tmp_path / "dedupe.jsonl"
    p.write_text(
        '{"key":"k1","payload":{"v":1},"ts":10}\n'
        '{"key":"k2","payload":{"v":2},"ts":20}\n'
        '{"key":"k3", broken tail\n',
        encoding="utf-8",
    )
    st = DedupeStore(p, max_keys=2)
    st.load()
    assert len(st.quarantined) == 1
    assert st.record("k1", {"v": 1}, ts=15) is False  # touches k1 as most recent
    assert st.record("k4", {"v": 4}, ts=30) is True   # evicts k2 (LRU)
    assert set(st.keys()) == {"k1", "k4"}
    st.compact()
    assert p.read_text(encoding="utf-8").strip().splitlines()[0].startswith('{"key": "k1"')
