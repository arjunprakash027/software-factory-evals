from event_parser import parse_events


def test_multiline_and_utc():
    raw = """
    {
      "ts": "2026-12-31T17:30:00+05:30",
      "service": "  Auth  ",
      "action": "LOGIN",
      "src_ip": "10.0.0.5"
    }
    """
    res = parse_events(raw)
    assert len(res.errors) == 0
    assert len(res.events) == 1
    assert res.events[0]["ts"] == "2026-12-31T12:00:00Z"
    assert res.events[0]["service"] == "auth"
    assert res.events[0]["action"] == "login"


def test_recovery_and_naive_ts():
    raw = "\n".join([
        '{"ts":"2026-12-31T12:00:00","service":"api","action":"get","src_ip":"10.0.0.1"}',
        '{"ts":"2026-12-31T12:00:00Z", broken',
        '{"ts":"2026-12-31T12:00:00Z","service":"api","action":"get","src_ip":"10.0.0.2"}',
    ])
    res = parse_events(raw)
    assert len(res.events) == 1
    assert res.events[0]["src_ip"] == "10.0.0.2"
    assert len(res.errors) == 2


def test_utf8_byte_limit():
    # Multi-byte UTF-8 characters exceed byte limit even if char length fits.
    line = '{"ts":"2026-12-31T12:00:00Z","service":"api","action":"note","src_ip":"10.0.0.1","msg":"' + ("é" * 40) + '"}'
    assert len(line) < 150 < len(line.encode("utf-8"))
    res = parse_events(line, max_bytes=150)
    assert len(res.events) == 0
    assert len(res.errors) == 1
