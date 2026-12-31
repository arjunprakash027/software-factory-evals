#!/usr/bin/env bash
set -euo pipefail

cat >/app/src/ledgerkit/ledger.py <<'PY'
"""Reference implementation of ledgerkit (milestones M1 through M10)."""

from __future__ import annotations

import csv
import io
import json
import os
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN
from pathlib import Path
from typing import Any

_MONEY_RE = re.compile(r"^([+-]?)(\d+)(?:\.(\d{1,2}))?$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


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
    frac = int((m.group(3) or "").ljust(2, "0"))
    return sign * (whole * 100 + frac)


def convert_cents(amount_cents: int, rate: str) -> int:
    if isinstance(amount_cents, bool) or not isinstance(amount_cents, int):
        raise ValueError("amount_cents must be an int")
    if isinstance(rate, bool) or not isinstance(rate, str) or not rate.strip():
        raise ValueError("rate must be a decimal string")
    try:
        dec_rate = Decimal(rate.strip())
    except InvalidOperation as exc:
        raise ValueError(f"invalid rate: {rate!r}") from exc
    if not dec_rate.is_finite() or dec_rate <= 0:
        raise ValueError(f"rate must be positive finite decimal: {rate!r}")
    converted = (Decimal(amount_cents) * dec_rate).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN)
    return int(converted)


class Ledger:
    def __init__(self) -> None:
        self._accounts: dict[str, dict[str, Any]] = {}
        self._txs: dict[str, dict[str, Any]] = {}
        self._reversed: set[str] = set()

    def open_account(self, name: str, *, allow_negative: bool = False, currency: str = "USD") -> None:
        if not isinstance(name, str) or not name.strip() or name.strip() != name:
            raise ValueError(f"invalid account name: {name!r}")
        if name in self._accounts:
            raise ValueError(f"duplicate account: {name!r}")
        if not isinstance(currency, str):
            raise ValueError(f"invalid currency: {currency!r}")
        cur = currency.strip().upper()
        if not _CURRENCY_RE.match(cur):
            raise ValueError(f"invalid currency: {currency!r}")
        self._accounts[name] = {
            "allow_negative": bool(allow_negative),
            "balance": 0,
            "currency": cur,
        }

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
        currencies: set[str] = set()
        total = 0
        for acct, raw_amt in lines:
            if acct not in self._accounts:
                raise ValueError(f"unknown account: {acct!r}")
            currencies.add(self._accounts[acct]["currency"])
            cents = parse_cents(raw_amt)
            if cents == 0:
                raise ValueError("zero-amount line not allowed")
            norm_lines.append([acct, cents])
            deltas[acct] = deltas.get(acct, 0) + cents
            total += cents

        if len(currencies) > 1:
            raise ValueError("currency_mismatch")
        if total != 0:
            raise ValueError(f"unbalanced transaction: sum={total}")

        if tx_id in self._txs:
            existing = self._txs[tx_id]
            if existing["lines"] == norm_lines and existing["memo"] == memo:
                return dict(existing)
            raise ValueError("idempotency_conflict")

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
            "schema_version": 2,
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
            str(k): {
                "allow_negative": bool(v["allow_negative"]),
                "balance": int(v["balance"]),
                "currency": str(v.get("currency") or "USD").strip().upper(),
            }
            for k, v in (data.get("accounts") or {}).items()
        }
        lg._txs = {}
        reversed_ids = set(data.get("reversed") or [])
        for tx_id, raw_tx in (data.get("txs") or {}).items():
            rec = dict(raw_tx)
            rec.setdefault("memo", "")
            rec.setdefault("ts", "")
            rec.setdefault("reverses", None)
            if rec.get("reverses"):
                reversed_ids.add(str(rec["reverses"]))
            lg._txs[str(tx_id)] = rec
        lg._reversed = reversed_ids
        return lg

    def append_journal(
        self,
        path: str | Path,
        tx_id: str,
        lines: list[tuple[str, str | int]],
        *,
        memo: str = "",
        ts: str = "",
    ) -> dict[str, Any]:
        rec = self.post(tx_id, lines, memo=memo, ts=ts)
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
        return rec

    def replay_journal(self, path: str | Path) -> list[str]:
        quarantined: list[str] = []
        target = Path(path)
        if not target.is_file():
            return quarantined
        for raw_line in target.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                if not isinstance(rec, dict) or "tx_id" not in rec or "lines" not in rec:
                    raise ValueError("missing fields")
                pairs = [(str(a), amt) for a, amt in rec["lines"]]
                self.post(
                    str(rec["tx_id"]),
                    pairs,
                    memo=str(rec.get("memo") or ""),
                    ts=str(rec.get("ts") or ""),
                )
            except (json.JSONDecodeError, ValueError, TypeError):
                quarantined.append(raw_line)
        return quarantined

    def export_statement_csv(
        self,
        account: str,
        *,
        start_ts: str = "",
        end_ts: str = "",
    ) -> str:
        if account not in self._accounts:
            raise ValueError(f"unknown account: {account!r}")
        entries: list[tuple[str, str, str, int]] = []
        for tx_id, rec in self._txs.items():
            ts = str(rec.get("ts") or "")
            memo = str(rec.get("memo") or "")
            delta = sum(int(amt) for acct, amt in rec["lines"] if acct == account)
            if delta != 0:
                entries.append((ts, tx_id, memo, delta))
        entries.sort(key=lambda item: (item[0], item[1]))

        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(["ts", "tx_id", "memo", "amount_cents", "running_balance_cents"])
        running = 0
        for ts, tx_id, memo, delta in entries:
            running += delta
            if start_ts and ts < start_ts:
                continue
            if end_ts and ts > end_ts:
                continue
            writer.writerow([ts, tx_id, memo, delta, running])
        return buf.getvalue()
PY
