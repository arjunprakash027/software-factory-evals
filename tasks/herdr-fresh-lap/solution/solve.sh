#!/usr/bin/env bash
set -euo pipefail

cat >/app/src/ledgerkit/ledger.py <<'PY'
"""Reference implementation of ledgerkit (milestones M1 through M6)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

_MONEY_RE = re.compile(r"^([+-]?)(\d+)(?:\.(\d{1,2}))?$")


def parse_cents(raw: str | int) -> int:
    if isinstance(raw, bool):
        raise ValueError("bool is not valid money")
    if isinstance(raw, int):
        return raw
    if not isinstance(raw, str):
        raise ValueError(f"unsupported money type: {type(raw).__name__}")
    text = raw.strip()
    m = _MONEY_RE.match(text)
    if not m:
        raise ValueError(f"invalid decimal money: {raw!r}")
    sign = -1 if m.group(1) == "-" else 1
    whole = int(m.group(2))
    frac_str = (m.group(3) or "").ljust(2, "0")
    frac = int(frac_str)
    return sign * (whole * 100 + frac)


class Ledger:
    def __init__(self) -> None:
        self._accounts: dict[str, dict[str, Any]] = {}
        self._txs: dict[str, dict[str, Any]] = {}
        self._reversed: set[str] = set()

    def open_account(self, name: str, *, allow_negative: bool = False) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("account name must be a non-empty string")
        key = name.strip()
        if key != name or key in self._accounts:
            raise ValueError(f"invalid or duplicate account: {name!r}")
        self._accounts[name] = {"allow_negative": bool(allow_negative), "balance": 0}

    def balance(self, name: str) -> int:
        if name not in self._accounts:
            raise ValueError(f"unknown account: {name!r}")
        return int(self._accounts[name]["balance"])

    def _apply_tx(
        self,
        tx_id: str,
        lines: list[tuple[str, str | int]],
        *,
        memo: str = "",
        ts: str = "",
        reverses: str | None = None,
    ) -> dict[str, Any]:
        if not isinstance(tx_id, str) or not tx_id.strip():
            raise ValueError("tx_id must be non-empty")
        if not isinstance(lines, list) or len(lines) < 2:
            raise ValueError("transaction requires at least 2 lines")

        norm_lines: list[list[Any]] = []
        deltas: dict[str, int] = {}
        total = 0
        for acct, raw_amt in lines:
            if acct not in self._accounts:
                raise ValueError(f"unknown account: {acct!r}")
            cents = parse_cents(raw_amt)
            if cents == 0:
                raise ValueError("zero-amount line not allowed")
            norm_lines.append([acct, cents])
            deltas[acct] = deltas.get(acct, 0) + cents
            total += cents

        if total != 0:
            raise ValueError(f"unbalanced transaction: sum={total}")

        if tx_id in self._txs:
            existing = self._txs[tx_id]
            if existing["lines"] == norm_lines and existing["memo"] == memo:
                return dict(existing)
            raise ValueError("idempotency_conflict")

        # Validate overdraft atomically before mutating any balance.
        for acct, delta in deltas.items():
            info = self._accounts[acct]
            if not info["allow_negative"] and info["balance"] + delta < 0:
                raise ValueError(f"overdraft on account {acct!r}")

        for acct, delta in deltas.items():
            self._accounts[acct]["balance"] += delta

        rec: dict[str, Any] = {
            "tx_id": tx_id,
            "lines": norm_lines,
            "memo": memo,
            "ts": ts,
            "reverses": reverses,
        }
        self._txs[tx_id] = rec
        if reverses is not None:
            self._reversed.add(reverses)
        return dict(rec)

    def post(
        self,
        tx_id: str,
        lines: list[tuple[str, str | int]],
        *,
        memo: str = "",
        ts: str = "",
    ) -> dict[str, Any]:
        return self._apply_tx(tx_id, lines, memo=memo, ts=ts)

    def reverse(self, orig_tx_id: str, rev_tx_id: str, *, memo: str = "") -> dict[str, Any]:
        if orig_tx_id not in self._txs:
            raise ValueError(f"unknown transaction: {orig_tx_id!r}")
        if orig_tx_id in self._reversed:
            raise ValueError(f"transaction already reversed: {orig_tx_id!r}")
        orig = self._txs[orig_tx_id]
        neg_lines: list[tuple[str, str | int]] = [(acct, -int(cents)) for acct, cents in orig["lines"]]
        return self._apply_tx(rev_tx_id, neg_lines, memo=memo, reverses=orig_tx_id)

    def trial_balance(self) -> dict[str, int]:
        return {k: int(self._accounts[k]["balance"]) for k in sorted(self._accounts)}

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "accounts": self._accounts,
            "txs": self._txs,
            "reversed": sorted(self._reversed),
        }
        tmp = target.with_suffix(target.suffix + f".tmp.{os.getpid()}")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(tmp, target)

    @classmethod
    def load(cls, path: str | Path) -> "Ledger":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        lg = cls()
        lg._accounts = {
            str(k): {"allow_negative": bool(v["allow_negative"]), "balance": int(v["balance"])}
            for k, v in (data.get("accounts") or {}).items()
        }
        lg._txs = dict(data.get("txs") or {})
        lg._reversed = set(data.get("reversed") or [])
        return lg
PY
