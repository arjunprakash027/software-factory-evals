from pipeline import run_pipeline


def test_pipeline_end_to_end():
    raw = "\n".join([
        '{"ts":"2026-12-31T17:30:00+05:30","service":"api.v1","action":"read","src_ip":"10.0.1.5","latency_ms":10}',
        '{"ts":"2026-12-31T12:00:00Z","service":"api.v1","action":"write","src_ip":"10.0.1.5","latency_ms":30}',
        '{"ts":"2026-12-31T12:00:00Z", bad json',
    ])
    rules = [
        {"id": "bad", "priority": 1, "cidr": "bad-cidr", "effect": "allow"},
        {"id": "allow-read", "priority": 10, "cidr": "10.0.1.0/24", "service": "api.v1", "action": "read", "effect": "allow"},
    ]
    out = run_pipeline(raw, rules)
    assert out["report"]["total"] == 2
    assert out["report"]["allowed"] == 1
    assert out["report"]["denied"] == 1
    assert out["report"]["p50_ms"] == 20.0
    assert len(out["parse_errors"]) == 1
    assert len(out["warnings"]) >= 1
