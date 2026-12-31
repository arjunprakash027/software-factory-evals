"""Held-out verifier tests for upgraded herdr-fresh-lap (milestones M1-M10)."""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest

from ledgerkit import Ledger, convert_cents, parse_cents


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
    lg.open_account("cash", currency="usd")
    assert lg.balance("cash") == 0
    for bad_name in ("", "   ", "cash", " lead", 123):
        with pytest.raises(ValueError):
            lg.open_account(bad_name)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        lg.open_account("badcur", currency="US")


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
    assert not list(tmp_path.glob("*.tmp*"))
    loaded = Ledger.load(out)
    assert loaded.trial_balance() == tb
    with pytest.raises(ValueError):
        loaded.reverse("x1", "x1-rev2")
    loaded.post("x2", [("zeta", "-7.50"), ("alpha", "7.50")], memo="final")
    assert loaded.balance("alpha") == 750


def test_m7_currency_mismatch_and_bankers_rounding() -> None:
    lg = Ledger()
    lg.open_account("usd_bank", allow_negative=True, currency="USD")
    lg.open_account("eur_wallet", currency="EUR")
    with pytest.raises(ValueError, match="currency_mismatch"):
        lg.post("fx-bad", [("usd_bank", "-10.00"), ("eur_wallet", "10.00")])

    # Banker's rounding (ROUND_HALF_EVEN): 1 * 2.5 -> 2; 3 * 0.5 -> 2.
    assert convert_cents(1, "2.5") == 2
    assert convert_cents(3, "0.5") == 2
    assert convert_cents(100, "0.855") == 86
    for bad_rate in (0.85, True, "0", "-1.2", "NaN", "bad"):
        with pytest.raises(ValueError):
            convert_cents(100, bad_rate)  # type: ignore[arg-type]


def test_m8_legacy_v1_snapshot_migration() -> None:
    loaded = Ledger.load(Path("/app/fixtures/v1_snapshot.json"))
    assert loaded.trial_balance() == {"bank": -1500, "wallet": 1500}
    # Reversing v1-a again must fail because v1-rev already reversed it.
    with pytest.raises(ValueError):
        loaded.reverse("v1-a", "v1-rev-dup")
    # Idempotency on migrated legacy transaction must still work.
    loaded.post("v1-a", [("bank", -2000), ("wallet", 2000)], memo="legacy deposit")
    assert loaded.balance("wallet") == 1500


def test_m9_journal_append_and_corrupt_tail_recovery(tmp_path: Path) -> None:
    lg = Ledger()
    lg.open_account("bank", allow_negative=True)
    lg.open_account("cash")
    quarantined = lg.replay_journal(Path("/app/fixtures/corrupt_wal.jsonl"))
    assert len(quarantined) == 1
    assert lg.balance("cash") == 750
    assert lg.balance("bank") == -750

    wal = tmp_path / "wal.jsonl"
    lg.append_journal(wal, "j9", [("bank", -100), ("cash", 100)], memo="live", ts="2026-05-03T10:00:00Z")
    # Replay onto a fresh ledger must recover j9 cleanly.
    lg2 = Ledger()
    lg2.open_account("bank", allow_negative=True)
    lg2.open_account("cash")
    assert lg2.replay_journal(wal) == []
    assert lg2.balance("cash") == 100


def test_m10_rfc4180_statement_export_and_running_balance() -> None:
    lg = Ledger()
    lg.open_account("bank", allow_negative=True)
    lg.open_account("cash")
    lg.post("t1", [("bank", -1000), ("cash", 1000)], memo="opening", ts="2026-06-01T00:00:00Z")
    lg.post("t2", [("cash", -250), ("bank", 250)], memo='coffee, "hot"\niced', ts="2026-06-02T00:00:00Z")
    lg.post("t3", [("bank", -500), ("cash", 500)], memo="topup", ts="2026-06-03T00:00:00Z")

    csv_text = lg.export_statement_csv("cash", start_ts="2026-06-02T00:00:00Z", end_ts="2026-06-03T23:59:59Z")
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert rows[0] == ["ts", "tx_id", "memo", "amount_cents", "running_balance_cents"]
    assert len(rows) == 3
    assert rows[1] == ["2026-06-02T00:00:00Z", "t2", 'coffee, "hot"\niced', "-250", "750"]
    assert rows[2] == ["2026-06-03T00:00:00Z", "t3", "topup", "500", "1250"]
