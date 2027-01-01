"""Check the public event-parser recovery contract in the guided smoke."""

import json

from event_parser import parse_events


def main() -> None:
    event = {
        "ts": "2025-03-12T10:00:00Z",
        "service": " smoke ",
        "action": "READ",
        "src_ip": "192.0.2.44",
    }
    truncated = '{"ts": "2025-03-12T10:00:00Z", "service": "incomplete"'
    result = parse_events(f"{truncated}\n{json.dumps(event)}")
    assert [item["src_ip"] for item in result.events] == [event["src_ip"]], (
        f"Lost a valid record after incomplete JSON: {result}"
    )
    assert [error["line"] for error in result.errors] == [1], result.errors

    pretty = json.dumps(event, indent=2)
    result = parse_events(f'{pretty}\n{{"ts":')
    assert [item["src_ip"] for item in result.events] == [event["src_ip"]], result
    assert [error["line"] for error in result.errors] == [len(pretty.splitlines()) + 1], result.errors
    print("Parser recovery check passed.")


if __name__ == "__main__":
    main()
