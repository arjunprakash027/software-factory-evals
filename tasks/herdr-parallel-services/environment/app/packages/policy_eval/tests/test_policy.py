from policy_eval import evaluate_event


def test_priority_and_cidr():
    event = {"ts": "2026-12-31T12:00:00Z", "service": "api", "action": "read", "src_ip": "10.0.0.15"}
    rules = [
        {"id": "low", "priority": 100, "cidr": "10.0.0.0/24", "service": "*", "action": "*", "effect": "deny"},
        {"id": "high", "priority": 10, "cidr": "10.0.0.0/28", "service": "api", "action": "read", "effect": "allow"},
    ]
    res = evaluate_event(event, rules)
    assert res.decision == "allow"
    assert res.rule_id == "high"


def test_wildcard_escaping_and_expiry():
    event = {"ts": "2026-12-31T12:00:00Z", "service": "svc.v1", "action": "get", "src_ip": "192.168.1.5"}
    rules = [
        {"id": "expired", "priority": 1, "cidr": "192.168.1.0/24", "service": "svc.v1", "action": "get", "effect": "allow", "expires_at": "2026-12-31T12:00:00Z"},
        {"id": "bad-dot", "priority": 2, "cidr": "192.168.1.0/24", "service": "svcXv1", "action": "get", "effect": "allow"},
    ]
    res = evaluate_event(event, rules)
    assert res.decision == "deny"
    assert res.reason == "default_deny"


def test_malformed_rule_skipped():
    event = {"ts": "2026-12-31T12:00:00Z", "service": "api", "action": "read", "src_ip": "10.0.0.2"}
    rules = [
        {"id": "bad", "priority": "oops", "cidr": "not-a-cidr", "effect": "maybe"},
        {"id": "ok", "priority": 5, "cidr": "10.0.0.0/8", "service": "api", "action": "read", "effect": "allow"},
    ]
    res = evaluate_event(event, rules)
    assert res.decision == "allow"
    assert len(res.warnings) == 1
