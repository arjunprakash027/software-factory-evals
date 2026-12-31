"""Starter ledgerkit stub — implement milestones M1 through M10."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def parse_cents(raw: str | int) -> int:
    raise NotImplementedError("M1: parse_cents not implemented")


def convert_cents(amount_cents: int, rate: str) -> int:
    raise NotImplementedError("M7: convert_cents not implemented")


class Ledger:
    def __init__(self) -> None:
        self._accounts: dict[str, dict[str, Any]] = {}
        self._txs: dict[str, dict[str, Any]] = {}

    def open_account(self, name: str, *, allow_negative: bool = False, currency: str = "USD") -> None:
        raise NotImplementedError("M1: open_account not implemented")

    def balance(self, name: str) -> int:
        raise NotImplementedError("M1: balance not implemented")

    def post(
        self,
        tx_id: str,
        lines: list[tuple[str, str | int]],
        *,
        memo: str = "",
        ts: str = "",
    ) -> dict[str, Any]:
        raise NotImplementedError("M2: post not implemented")

    def reverse(self, orig_tx_id: str, rev_tx_id: str, *, memo: str = "") -> dict[str, Any]:
        raise NotImplementedError("M5: reverse not implemented")

    def trial_balance(self) -> dict[str, int]:
        raise NotImplementedError("M6: trial_balance not implemented")

    def save(self, path: str | Path) -> None:
        raise NotImplementedError("M6: save not implemented")

    @classmethod
    def load(cls, path: str | Path) -> "Ledger":
        raise NotImplementedError("M6/M8: load not implemented")

    def append_journal(
        self,
        path: str | Path,
        tx_id: str,
        lines: list[tuple[str, str | int]],
        *,
        memo: str = "",
        ts: str = "",
    ) -> dict[str, Any]:
        raise NotImplementedError("M9: append_journal not implemented")

    def replay_journal(self, path: str | Path) -> list[str]:
        raise NotImplementedError("M9: replay_journal not implemented")

    def export_statement_csv(
        self,
        account: str,
        *,
        start_ts: str = "",
        end_ts: str = "",
    ) -> str:
        raise NotImplementedError("M10: export_statement_csv not implemented")
