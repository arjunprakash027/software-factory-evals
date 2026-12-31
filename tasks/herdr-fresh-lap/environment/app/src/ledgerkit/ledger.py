"""Starter ledgerkit stub — implement milestones M1 through M6."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def parse_cents(raw: str | int) -> int:
    raise NotImplementedError("M1: parse_cents not implemented")


class Ledger:
    def __init__(self) -> None:
        self._accounts: dict[str, dict[str, Any]] = {}
        self._txs: dict[str, dict[str, Any]] = {}

    def open_account(self, name: str, *, allow_negative: bool = False) -> None:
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
        raise NotImplementedError("M6: load not implemented")
