"""Maxio Points: what this PC earned by using maxio, spent inside it, and topped up.

One append-only file, points.jsonl, in maxio's data folder. Every line is one entry and carries
the hash of the line before it, so a balance can always be recomputed from the start and a file
that was cut short or edited by hand is noticed. The hash chain makes the file tamper-evident,
not tamper-proof: anyone with the file can rewrite all of it. Points that will ever be worth
something outside this PC must therefore be checked by something that is not this PC (a top-up is
checked on-chain; earned points will need a server before they can leave the app).

Points are whole numbers. Earning has daily caps so leaving maxio open does not mint points.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..ai.download import data_dir

GENESIS = "0" * 64


@dataclass(frozen=True)
class Rule:
    points: int
    per_day: int  # how many times a day it counts
    label: str


# What earns points. Only real work that the user asked for, or that ran for them, counts.
EARN = {
    "brief": Rule(5, 1, "Read the morning brief"),
    "chart": Rule(2, 5, "Read a chart"),
    "score": Rule(10, 1, "Measured this PC"),
    "guard": Rule(2, 5, "Checked a wallet or a transaction"),
    "pdf": Rule(2, 3, "Read a PDF"),
    "transcribe": Rule(3, 2, "Transcribed a recording"),
    "image": Rule(1, 5, "Painted a picture"),
    "upscale": Rule(2, 2, "Upscaled a video or picture"),
}


@dataclass(frozen=True)
class Entry:
    seq: int
    at: str  # ISO 8601, UTC, seconds
    kind: str  # "earn", "spend" or "topup"
    amount: int  # positive for earn and topup, negative for spend
    reason: str  # a key of EARN, an item id, or "topup"
    ref: str  # for a topup the transaction hash; otherwise ""
    prev: str
    hash: str

    def body(self) -> dict:
        return {"seq": self.seq, "at": self.at, "kind": self.kind, "amount": self.amount,
                "reason": self.reason, "ref": self.ref, "prev": self.prev}


def digest(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class Ledger:
    def __init__(self, path: Path | None = None, clock=_now) -> None:
        self._path = path
        self._clock = clock
        self._lock = threading.Lock()

    @property
    def path(self) -> Path:
        return self._path or data_dir() / "points.jsonl"

    # ---- reading -------------------------------------------------------------------------------
    def entries(self) -> list[Entry]:
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        out = []
        for line in lines:
            try:
                d = json.loads(line)
                out.append(Entry(int(d["seq"]), str(d["at"]), str(d["kind"]), int(d["amount"]), str(d["reason"]),
                                 str(d.get("ref", "")), str(d["prev"]), str(d["hash"])))
            except (ValueError, KeyError, TypeError):
                break  # a half-written last line after a power cut: everything before it still counts
        return out

    def verify(self) -> bool:
        """Does every entry follow from the one before it?"""
        prev = GENESIS
        for i, e in enumerate(self.entries()):
            if e.seq != i or e.prev != prev or digest(e.body()) != e.hash:
                return False
            prev = e.hash
        return True

    def balance(self) -> int:
        return sum(e.amount for e in self.entries())

    def today(self, reason: str) -> int:
        day = self._clock().date().isoformat()
        return sum(1 for e in self.entries() if e.kind == "earn" and e.reason == reason and e.at.startswith(day))

    def has_ref(self, ref: str) -> bool:
        return bool(ref) and any(e.ref == ref for e in self.entries())

    # ---- writing -------------------------------------------------------------------------------
    def _append(self, kind: str, amount: int, reason: str, ref: str = "") -> Entry:
        old = self.entries()
        prev = old[-1].hash if old else GENESIS
        body = {"seq": len(old), "at": self._clock().isoformat().replace("+00:00", "Z"), "kind": kind,
                "amount": amount, "reason": reason, "ref": ref, "prev": prev}
        entry = Entry(**body, hash=digest(body))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        text = self.path.read_text(encoding="utf-8") if self.path.exists() else ""
        if text and not text.endswith("\n"):  # a torn last line from a power cut: drop it before appending
            text = text[: text.rfind("\n") + 1]
            self.path.write_text(text, encoding="utf-8")
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({**body, "hash": entry.hash}, separators=(",", ":")) + "\n")
            f.flush()
        return entry

    def earn(self, reason: str) -> Entry | None:
        """Points for something that just happened, unless today's cap for it is reached."""
        rule = EARN.get(reason)
        if rule is None:
            return None
        with self._lock:
            if self.today(reason) >= rule.per_day:
                return None
            return self._append("earn", rule.points, reason)

    def spend(self, item: str, cost: int) -> Entry | None:
        """Take ``cost`` points for ``item``; None when the balance is too small."""
        if cost <= 0:
            raise ValueError("cost must be positive")
        with self._lock:
            if self.balance() < cost:
                return None
            return self._append("spend", -cost, item)

    def topup(self, amount: int, tx_hash: str) -> Entry | None:
        """Points bought with $MAXIO, once per transaction. The caller has checked the transaction on-chain."""
        if amount <= 0 or not tx_hash:
            raise ValueError("a top-up needs a positive amount and a transaction hash")
        with self._lock:
            if self.has_ref(tx_hash):
                return None
            return self._append("topup", amount, "topup", tx_hash)


LEDGER = Ledger()
