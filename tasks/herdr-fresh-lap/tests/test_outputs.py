"""Held-out verifier tests for herdr-fresh-lap (milestones M1-M6)."""

from __future__ import annotations

from pathlib import Path

import pytest

from ledgerkit import Ledger, parse_cents


def test_m1_parse_cents_and_accounts() -> None:
    assert parse_cents("12.50") == 1250
    assert parse_cents("10") == 1000
    assert parse_cents("-0.05") == -5
    assert parse_cents("+3.5") == 350
    assert parse_cents(42) == 42
    for bad in ("1.234", "NaN", "", 1.5, True, False, "abc"):
        with pytest.raises(ValueError):
            parse_cents(bad)  # type: ignore[arg-type]

    lg = Ledger()
    lg.open_account("cash")
    assert lg.balance("cash") == 0
    for bad_name in ("", "   ", "cash", 123):
        with pytest.raises(ValueError):
            lg.open_account(bad_name)  # type: ignore[arg-type]


def test_m2_balanced_double_entry_postings() -> None:
    lg = Ledger()
    lg.open_account("bank", allow_negative=True)
    lg.open_account("cash")
    tx = lg.post("t1", [("bank", "-10.25"), ("cash", "10.25")], memo="atm", ts="2026-12-31T12:00:00Z")
    assert tx["tx_id"] == "t1"
    assert lg.balance("bank") == -1025
    assert lg.balance("cash") == 1025

    with pytest.raises(ValueError):
        lg.post("t-unbal", [("bank", "-10.00"), ("cash", "9.99")])
    with pytest.raises(ValueError):
        lg.post("t-zero", [("bank", "0"), ("cash", "0")])
    with pytest.raises(ValueError):
        lg.post("t-one", [("cash", "0")])
    with pytest.raises(ValueError):
        lg.post("t-missing", [("nope", "-1.00"), ("cash", "1.00")])
    with pytest.raises(ValueError):
        lg.post("", [("bank", "-1.00"), ("cash", "1.00")])


def test_m3_overdraft_protection_and_atomicity() -> None:
    lg = Ledger()
    lg.open_account("bank", allow_negative=True)
    lg.open_account("alice")
    lg.open_account("bob")
    lg.post("seed", [("bank", "-5.00"), ("alice", "5.00")])
    with pytest.raises(ValueError):
        lg.post("over", [("alice", "-6.00"), ("bob", "6.00")])
    assert lg.balance("alice") == 500
    assert lg.balance("bob") == 0
    assert lg.balance("bank") == -500
    assert sum(lg.trial_balance().values()) == 0


def test_m4_idempotent_replay_and_conflict() -> None:
    lg = Ledger()
    lg.open_account("bank", allow_negative=True)
    lg.open_account("cash")
    tx1 = lg.post("idem1", [("bank", "-20.00"), ("cash", "20.00")], memo="pay")
    tx2 = lg.post("idem1", [("bank", "-20.00"), ("cash", "20.00")], memo="pay")
    assert tx1["tx_id"] == tx2["tx_id"]
    assert lg.balance("cash") == 2000

    with pytest.raises(ValueError, match="idempotency_conflict"):
        lg.post("idem1", [("bank", "-25.00"), ("cash", "25.00")], memo="pay")
    with pytest.raises(ValueError, match="idempotency_conflict"):
        lg.post("idem1", [("bank", "-20.00"), ("cash", "20.00")], memo="different")


def test_m5_reversals_and_double_reverse_guard() -> None:
    lg = Ledger()
    lg.open_account("bank", allow_negative=True)
    lg.open_account("alice")
    lg.open_account("bob")
    lg.post("p1", [("bank", "-10.00"), ("alice", "10.00")])
    rev = lg.reverse("p1", "r1", memo="oops")
    assert rev["reverses"] == "p1"
    assert lg.balance("alice") == 0
    assert lg.balance("bank") == 0

    with pytest.raises(ValueError):
        lg.reverse("p1", "r2")
    with pytest.raises(ValueError):
        lg.reverse("missing", "r3")

    # Cannot reverse if beneficiary already spent the funds and cannot go negative.
    lg.post("p2", [("bank", "-10.00"), ("alice", "10.00")])
    lg.post("spend", [("alice", "-8.00"), ("bob", "8.00")])
    with pytest.raises(ValueError):
        lg.reverse("p2", "r-over")
    assert lg.balance("alice") == 200


def test_m6_trial_balance_and_json_roundtrip(tmp_path: Path) -> None:
    lg = Ledger()
    lg.open_account("zeta", allow_negative=True)
    lg.open_account("alpha")
    lg.post("x1", [("zeta", "-15.75"), ("alpha", "15.75")], memo="init")
    lg.reverse("x1", "x1-rev")
    lg.post("x2", [("zeta", "-7.50"), ("alpha", "7.50")], memo="final")

    tb = lg.trial_balance()
    assert list(tb.keys()) == ["alpha", "zeta"]
    assert tb == {"alpha": 750, "zeta": -750}
    assert sum(tb.values()) == 0

    out = tmp_path / "ledger.json"
    lg.save(out)
    loaded = Ledger.load(out)
    assert loaded.trial_balance() == tb
    # Reversing x1 again after reload must still fail.
    with pytest.raises(ValueError):
        loaded.reverse("x1", "x1-rev2")
    # Idempotency after reload must still work.
    loaded.post("x2", [("zeta", "-7.50"), ("alpha", "7.50")], memo="final")
    assert loaded.balance("alpha") == 750
