from ledgerkit import Ledger, parse_cents


def test_smoke_m1_m2():
    assert parse_cents("12.50") == 1250
    lg = Ledger()
    lg.open_account("bank", allow_negative=True)
    lg.open_account("cash")
    lg.post("tx1", [("bank", "-10.00"), ("cash", "10.00")], memo="seed")
    assert lg.balance("cash") == 1000
    assert lg.balance("bank") == -1000
